from collections.abc import Sequence

from questengine.registry.types import MemberStatus, OrganizationStatus
from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.identity.app_user import AppUser
from app.model.identity.member import Member
from app.model.identity.organization import Organization
from app.repository.base import BaseRepository, SortOrder


class OrganizationRepository(BaseRepository[Organization]):
    """Data access repository for identity.organization."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        super().__init__(Organization, session)


    async def find_by_slug(self, slug: str) -> Organization | None:
        """Fetch an organization by its unique URL slug."""
        stmt = select(Organization).where(Organization.slug == slug).limit(1)
        return await self.session.scalar(stmt)


    async def exists_by_slug(self, slug: str) -> bool:
        """Check whether an organization with the given slug exists."""
        stmt = (
            select(1)
            .select_from(Organization)
            .where(Organization.slug == slug)
            .limit(1)
        )
        return (await self.session.scalar(stmt)) is not None


    async def find_active_users_by_org_ids(
        self,
        org_ids: Sequence[int],
    ) -> Sequence[tuple[int, AppUser]]:
        """Fetch (org_id, AppUser) tuples for active members across the given organization IDs."""
        if not org_ids:
            return []
        stmt = (
            select(Member.org_id, AppUser)
            .join(AppUser, Member.user_id == AppUser.id)
            .where(
                Member.org_id.in_(org_ids),
                Member.status == MemberStatus.ORG_ACTIVE,
            )
        )
        result = await self.session.execute(stmt)
        return result.all()


    async def find_by_member_ids(self, member_ids: Sequence[int]) -> dict[int, Organization | None]:
        """Batch-fetch organizations keyed by member_id to eliminate N+1 queries on Member.organization."""
        if not member_ids:
            return {}
        stmt = (
            select(Member.id, Organization)
            .join(Organization, Organization.id == Member.org_id)
            .where(Member.id.in_(member_ids))
        )
        res = await self.session.execute(stmt)
        mapping: dict[int, Organization | None] = {mid: None for mid in member_ids}
        for mid, org in res.all():
            mapping[mid] = org
        return mapping


    async def find_page_filtered(
        self,
        status: OrganizationStatus | None = None,
        page_number: int = 0,
        page_size: int = 20,
        sort_by: ColumnElement | None = None,
        sort_order: SortOrder = SortOrder.ASC,
    ) -> tuple[list[Organization], int]:
        """Fetch a paginated list of organizations optionally filtered by status."""
        filters: list[ColumnElement[bool]] = []
        if status is not None:
            filters.append(Organization.status == status)
        return await self.find_page(
            *filters,
            page_number=page_number,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
        )
