from collections.abc import Sequence

from questengine.registry.types import MemberStatus
from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.identity.member import Member
from app.model.identity.member_role import MemberRole
from app.model.identity.role import Role
from app.repository.base import BaseRepository, SortOrder


class MemberRepository(BaseRepository[Member]):
    """Data access repository for identity.member."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        super().__init__(Member, session)


    async def find_by_user_id(self, user_id: int) -> Member | None:
        """Fetch a member persona by the underlying auth app_user id."""
        stmt = select(Member).where(Member.user_id == user_id).limit(1)
        return await self.session.scalar(stmt)


    async def find_roles_by_user_id(self, user_id: int) -> list[str]:
        """Fetch active role names assigned to a member across their current organization."""
        stmt = (
            select(Role.name)
            .join(MemberRole, MemberRole.role_id == Role.id)
            .join(Member, Member.id == MemberRole.member_id)
            .where(
                Member.user_id == user_id,
                Member.status == MemberStatus.ORG_ACTIVE,
            )
            .distinct()
        )
        res = await self.session.scalars(stmt)
        return list(res.all())


    async def find_by_org_ids(self, org_ids: Sequence[int]) -> dict[int, list[Member]]:
        """Batch-fetch members grouped by org_id to eliminate N+1 queries."""
        if not org_ids:
            return {}
        stmt = (
            select(Member)
            .where(Member.org_id.in_(org_ids))
            .order_by(Member.id.asc())
        )
        res = await self.session.scalars(stmt)
        mapping: dict[int, list[Member]] = {oid: [] for oid in org_ids}
        for member in res.all():
            if member.org_id is not None and member.org_id in mapping:
                mapping[member.org_id].append(member)
        return mapping


    async def find_page_filtered(
        self,
        org_id: int | None = None,
        status: MemberStatus | None = None,
        page_number: int = 0,
        page_size: int = 20,
        sort_by: ColumnElement | None = None,
        sort_order: SortOrder = SortOrder.ASC,
    ) -> tuple[list[Member], int]:
        """Fetch a paginated list of members optionally filtered by organization and status."""
        filters: list[ColumnElement[bool]] = []
        if org_id is not None:
            filters.append(Member.org_id == org_id)
        if status is not None:
            filters.append(Member.status == status)
        return await self.find_page(
            *filters,
            page_number=page_number,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
        )
