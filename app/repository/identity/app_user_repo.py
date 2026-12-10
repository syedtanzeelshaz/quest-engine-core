from questengine.registry.types import UserStatus
from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.primitives.enums import Experience
from app.model.identity.app_user import AppUser
from app.repository.base import BaseRepository, SortOrder


class AppUserRepository(BaseRepository[AppUser]):
    """Data access repository for identity.app_user."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        super().__init__(AppUser, session)


    async def find_by_email(self, email: str) -> AppUser | None:
        """Fetch a user by their unique email address."""
        stmt = select(AppUser).where(AppUser.email == email).limit(1)
        return await self.session.scalar(stmt)


    async def find_by_email_and_experience(
        self, email: str, experience: Experience | str
    ) -> AppUser | None:
        """Fetch a user by email address scoped to a specific experience."""
        stmt = (
            select(AppUser)
            .where(
                AppUser.email == email,
                AppUser.experience == experience,
            )
            .limit(1)
        )
        return await self.session.scalar(stmt)


    async def exists_by_email(self, email: str) -> bool:
        """Check whether a user with the given email exists."""
        stmt = select(1).select_from(AppUser).where(AppUser.email == email).limit(1)
        return (await self.session.scalar(stmt)) is not None


    async def find_page_filtered(
        self,
        status: UserStatus | None = None,
        page_number: int = 0,
        page_size: int = 20,
        sort_by: ColumnElement | None = None,
        sort_order: SortOrder = SortOrder.ASC,
    ) -> tuple[list[AppUser], int]:
        """Fetch a paginated list of users optionally filtered by status."""
        filters: list[ColumnElement[bool]] = []
        if status is not None:
            filters.append(AppUser.status == status)
        return await self.find_page(
            *filters,
            page_number=page_number,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
        )

