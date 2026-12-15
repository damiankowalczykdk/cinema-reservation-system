import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import stripe
from core.config import settings
from core.exceptions import ConflictException
from core.http_client import ServiceRequestClient
from domain.model.payment import Payment, Status
from domain.schemas.payment import CheckoutSessionRead, CreatePayment
from fastapi.exceptions import HTTPException
from repository.payment import PaymentRepository
from sqlalchemy.exc import IntegrityError
from temporalio.client import Client
from temporalio.service import RPCError

logger = logging.getLogger(__name__)


class PaymentService:
    def __init__(
        self,
        repository: PaymentRepository,
        client: stripe.StripeClient,
        cinema_client: ServiceRequestClient,
        temporal_client: Client,
    ) -> None:
        self.repository = repository
        self.client = client
        self.cinema_client = cinema_client
        self.temporal_client = temporal_client

    async def create_checkout_session(
        self, create_payment: CreatePayment, user_id: str | None = None
    ) -> CheckoutSessionRead:
        currency, amount = await self._get_total(create_payment.group_id)

        try:
            existing_payment = await self._handle_existing_payment(
                create_payment.group_id
            )
            if existing_payment is not None:
                return existing_payment

            stripe_expires_at = await self._extend_hold(create_payment.group_id)

            checkout_session = await self._create_stripe_session(
                create_payment.group_id, currency, amount, stripe_expires_at
            )

            await self.repository.add(
                Payment(
                    group_id=create_payment.group_id,
                    user_id=user_id,
                    amount=int(amount),
                    currency=currency,
                    status=Status.PENDING,
                    stripe_session_id=checkout_session.id,
                )
            )

        except IntegrityError:
            raise ConflictException("Payment already in progress")

        except stripe.StripeError:
            logger.exception("Stripe checkout session failed")
            raise HTTPException(status_code=502, detail="Payment provider error")

        return CheckoutSessionRead(checkout_url=checkout_session.url)

    async def fulfill(
        self,
        stripe_session_id: str,
        event_type: str,
        payment_status: str,
        group_id: int,
    ) -> None:
        payment = await self.repository.get_by_stripe_session_id(stripe_session_id)

        if payment is None:
            return

        if payment.status in (Status.COMPLETED, Status.REFUNDED):
            return

        if payment_status == "paid":
            payment.status = Status.COMPLETED

            try:
                await self.cinema_client.request(
                    "POST", f"/reservation/{group_id}/confirm"
                )

            except HTTPException as e:
                if e.status_code == 409:
                    logger.warning(
                        f"Reservation {group_id} cancelled before payment confirmation, refunding"
                    )
                    await self._refund_payment(payment)
                    await self.repository.update(payment)
                    return
                raise

            try:
                await self.temporal_client.get_workflow_handle(
                    f"reservations-{group_id}"
                ).signal("paid")

            except RPCError:
                logger.warning(
                    f"Workflow for group {group_id} not running, skipping paid signal"
                )

        if event_type in (
            "checkout.session.expired",
            "checkout.session.async_payment_failed",
        ):
            payment.status = Status.FAILED

        await self.repository.update(payment)

        return

    async def refund(self, group_id: int) -> None:
        reservation_active = await self.repository.get_by_active_group_id(group_id)
        checkout_session = self.client.v1.checkout.sessions

        if reservation_active is None:
            return

        try:
            if reservation_active.status == Status.PENDING:
                await checkout_session.expire_async(
                    reservation_active.stripe_session_id
                )
                reservation_active.status = Status.FAILED
                await self.repository.update(reservation_active)

        except stripe.StripeError:
            try:
                session_retrieve = await checkout_session.retrieve_async(
                    reservation_active.stripe_session_id
                )
                if session_retrieve.status == "open":
                    raise HTTPException(
                        status_code=502, detail="Payment provider error"
                    )

                if session_retrieve.status == "complete":
                    reservation_active.status = Status.COMPLETED

                if session_retrieve.status == "expired":
                    reservation_active.status = Status.FAILED
                    await self.repository.update(reservation_active)

            except stripe.StripeError:
                raise HTTPException(status_code=502, detail="Payment provider error")

        if reservation_active.status != Status.COMPLETED:
            return

        await self._refund_payment(reservation_active)
        await self.repository.update(reservation_active)
        return

    async def stripe_webhook(self, payload: bytes, sig_header: str | None) -> None:

        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.stripe_webhook_secret
            )
        except ValueError:
            raise HTTPException(status_code=400)
        except stripe.error.SignatureVerificationError:
            raise HTTPException(status_code=400)

        if event.type in (
            "checkout.session.completed",
            "checkout.session.expired",
            "checkout.session.async_payment_succeeded",
            "checkout.session.async_payment_failed",
        ):
            await self.fulfill(
                event.data.object.id,
                event.type,
                event.data.object.payment_status,
                int(event.data.object.metadata.group_id),
            )

    async def _refund_payment(self, payment: Payment) -> None:
        try:
            checkout_session = await self.client.v1.checkout.sessions.retrieve_async(
                payment.stripe_session_id
            )
            payment_intent = checkout_session.payment_intent

            if not isinstance(payment_intent, str):
                raise HTTPException(status_code=502, detail="Payment provider error")

            await self.client.v1.refunds.create_async(
                {"payment_intent": payment_intent}
            )
            payment.status = Status.REFUNDED

        except stripe.StripeError:
            logger.exception("Stripe refund failed")
            raise HTTPException(status_code=502, detail="Payment provider error")

    async def _get_total(self, group_id: int) -> tuple[str, Decimal]:
        response: dict[str, str] = await self.cinema_client.request(
            "GET", f"/reservation/{group_id}/total"
        )
        currency = response["currency"]
        amount = Decimal(response["total_price"]) * 100

        return currency, amount

    async def _handle_existing_payment(
        self, group_id: int
    ) -> CheckoutSessionRead | None:
        reservation_active = await self.repository.get_by_active_group_id(group_id)

        if reservation_active is not None:
            if reservation_active.status == Status.PENDING:
                checkout_active_session = (
                    await self.client.v1.checkout.sessions.retrieve_async(
                        reservation_active.stripe_session_id
                    )
                )

                if checkout_active_session.status == "expired":
                    reservation_active.status = Status.FAILED
                    await self.repository.update(reservation_active)

                else:
                    return CheckoutSessionRead(checkout_url=checkout_active_session.url)

            elif reservation_active.status == Status.COMPLETED:
                raise ConflictException("Reservation already paid")

            elif reservation_active.status == Status.REFUNDED:
                raise ConflictException("Reservation already refunded")

        return None

    async def _extend_hold(self, group_id: int) -> int:
        extend_response: dict[str, str] = await self.cinema_client.request(
            "POST", f"/reservation/{group_id}/extend"
        )

        hold_expires_at = datetime.fromisoformat(extend_response["expires_at"])
        stripe_session = datetime.now(UTC) + timedelta(
            minutes=settings.stripe_min_session_minutes
        )

        if hold_expires_at < stripe_session + timedelta(minutes=settings.buffer):
            raise ConflictException("Reservation hold too short to start payment")

        return int(stripe_session.timestamp())

    async def _create_stripe_session(
        self, group_id: int, currency: str, amount: Decimal, stripe_expires_at: int
    ) -> stripe.checkout.Session:
        checkout_session = await self.client.v1.checkout.sessions.create_async(
            params={
                "line_items": [
                    {
                        "price_data": {
                            "currency": currency,
                            "product_data": {"name": f"Reservation {group_id}"},
                            "unit_amount": int(amount),
                        },
                        "quantity": 1,
                    },
                ],
                "mode": "payment",
                "success_url": f"{settings.frontend_url}/booking/confirmation?session_id={{CHECKOUT_SESSION_ID}}",
                "metadata": {"group_id": str(group_id)},
                "expires_at": stripe_expires_at,
                # Provide a name (for example, hosted_web_0001) to label this Checkout integration and measure its conversion independently
                "integration_identifier": "cinema-reservation-checkout",
            }
        )
        return checkout_session
