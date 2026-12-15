from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
import stripe
from api.dependencies import get_cinema_client, get_stripe_client, get_temporal_client
from core.database import Base, get_db
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from main import app
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from testcontainers.community.postgres import PostgresContainer


@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:16-alpine", driver="asyncpg") as container:
        yield container


@pytest_asyncio.fixture(scope="session")
async def engine(postgres_container) -> AsyncGenerator[AsyncEngine]:
    engine = create_async_engine(postgres_container.get_connection_url())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(engine: AsyncEngine) -> AsyncGenerator[AsyncSession]:
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        yield session
        await session.rollback()


@pytest.fixture
def fake_stripe_client():
    mock = AsyncMock()
    mock.v1.checkout.sessions.create_async.return_value = AsyncMock(
        id="cs_123",
        url="https://checkout.stripe.com/test",
        expires_at=datetime.now(UTC),
    )
    mock.v1.checkout.sessions.retrieve_async.return_value = AsyncMock(
        status="open",
        url="https://checkout.stripe.com/test",
        payment_intent="pi_123",
        expires_at=datetime.now(UTC),
    )
    return mock


@pytest.fixture
def fake_stripe_client_stripe_error():
    mock = AsyncMock()
    mock.v1.checkout.sessions.create_async.side_effect = stripe.StripeError()
    mock.v1.checkout.sessions.retrieve_async.side_effect = stripe.StripeError()
    return mock


@pytest.fixture
async def fake_stripe_client_provider_error():
    mock = AsyncMock()
    mock.v1.checkout.sessions.create_async.return_value = AsyncMock(
        id="cs_123", url="https://checkout.stripe.com/test"
    )
    mock.v1.checkout.sessions.retrieve_async.return_value = AsyncMock(
        status="open", url="https://checkout.stripe.com/test", payment_intent=123
    )
    return mock


@pytest.fixture
def fake_stripe_client_expired():
    mock = AsyncMock()
    mock.v1.checkout.sessions.create_async.return_value = AsyncMock(
        id="cs_123", url="https://checkout.stripe.com/test"
    )
    mock.v1.checkout.sessions.retrieve_async.return_value = AsyncMock(
        status="expired",
        url="https://checkout.stripe.com/test",
        payment_intent="pi_123",
    )
    return mock


@pytest_asyncio.fixture
async def fake_cinema_client():
    mock = AsyncMock()
    mock.request.return_value = {
        "total_price": "100",
        "currency": "PLN",
        "expires_at": (datetime.now(UTC) + timedelta(minutes=60)).isoformat(),
    }
    return mock


@pytest_asyncio.fixture
async def fake_cinema_client_expire_time():
    mock = AsyncMock()
    mock.request.return_value = {
        "total_price": "100",
        "currency": "zł",
        "expires_at": (datetime.now(UTC) - timedelta(minutes=60)).isoformat(),
    }
    return mock


@pytest_asyncio.fixture
async def fake_cinema_client_conflict():
    mock = AsyncMock()
    mock.request.side_effect = HTTPException(status_code=409)
    return mock


@pytest_asyncio.fixture
async def fake_cinema_client_unavailable():
    mock = AsyncMock()
    mock.request.side_effect = HTTPException(status_code=503)
    return mock


@pytest.fixture
async def mock_temporal_client() -> AsyncMock:
    mock = AsyncMock()
    mock.get_workflow_handle = MagicMock(return_value=AsyncMock())
    return mock


@pytest_asyncio.fixture
async def client(
    db_session, fake_cinema_client, fake_stripe_client, mock_temporal_client
):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    app.dependency_overrides[get_stripe_client] = lambda: fake_stripe_client
    app.dependency_overrides[get_cinema_client] = lambda: fake_cinema_client
    app.dependency_overrides[get_temporal_client] = lambda: mock_temporal_client

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client
    app.dependency_overrides.clear()
