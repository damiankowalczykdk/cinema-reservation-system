from collections.abc import Sequence
from datetime import UTC, datetime

from domain.models.cinema import Cinema
from domain.models.hall import Hall
from domain.models.movie import Genre, Movie
from domain.models.screening import Screening
from sqlalchemy import RowMapping, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from repositories.generic import GenericRepository


class ScreeningRepository(GenericRepository[Screening]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Screening)

    async def get_overlapping_screenings(
        self, hall_id: int, start_time: datetime, end_time: datetime
    ) -> Sequence[Screening]:
        existing_end_time = Screening.start_time + func.make_interval(
            0, 0, 0, 0, 0, Movie.duration_minutes
        )

        stmt = (
            select(Screening)
            .join(Movie, Movie.id == Screening.movie_id)
            .where(
                Screening.hall_id == hall_id,
                Screening.start_time < end_time,
                existing_end_time > start_time,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_search_screenings(
        self,
        movie_id: int | None,
        cinema_id: int | None,
        date_from: datetime | None,
        date_to: datetime | None,
        city: str | None,
        genre: Genre | None,
    ) -> Sequence[RowMapping]:
        conditions = [Screening.start_time > datetime.now(UTC)]

        if movie_id is not None:
            conditions.append(Screening.movie_id == movie_id)

        if cinema_id is not None:
            conditions.append(Hall.cinema_id == cinema_id)

        if date_from is not None:
            conditions.append(Screening.start_time >= date_from)

        if date_to is not None:
            conditions.append(Screening.start_time <= date_to)

        if city is not None:
            conditions.append(func.lower(Cinema.city) == city.lower())

        if genre is not None:
            conditions.append(Movie.genre == genre)

        stmt = (
            select(
                Screening.id.label("screening_id"),
                Movie.id.label("movie_id"),
                Movie.title.label("movie_title"),
                Cinema.id.label("cinema_id"),
                Cinema.name.label("cinema_name"),
                Hall.id.label("hall_id"),
                Screening.start_time.label("start_time"),
                Screening.price.label("price"),
                Movie.poster_path.label("poster_path"),
                Cinema.city.label("city"),
                Movie.genre.label("genre"),
                Movie.duration_minutes.label("duration_minutes"),
                Movie.release_date.label("release_date"),
                Movie.description.label("description"),
                Movie.trailer_key.label("trailer_key"),
            )
            .join(Hall, Hall.id == Screening.hall_id)
            .where(*conditions)
            .join(Movie, Movie.id == Screening.movie_id)
            .join(Cinema, Cinema.id == Hall.cinema_id)
            .order_by(Screening.start_time)
        )
        result = await self.session.execute(stmt)
        return result.mappings().all()
