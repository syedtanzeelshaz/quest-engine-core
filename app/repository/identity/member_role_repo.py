from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.identity.member_role import MemberRole
from app.repository.base import BaseRepository


class MemberRoleRepository(BaseRepository[MemberRole]):
    """Data access repository for identity.member_role."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        super().__init__(MemberRole, session)


    async def exists_for_member_and_role(self, member_id: int, role_id: int) -> bool:
        """Check whether a member already holds the specified role."""
        stmt = (
            select(1)
            .select_from(MemberRole)
            .where(
                MemberRole.member_id == member_id,
                MemberRole.role_id == role_id,
            )
            .limit(1)
        )
        return (await self.session.scalar(stmt)) is not None


    async def assign_role(self, member_id: int, role_id: int) -> MemberRole:
        """Idempotently assign a role to a member and flush."""
        stmt = (
            select(MemberRole)
            .where(
                MemberRole.member_id == member_id,
                MemberRole.role_id == role_id,
            )
            .limit(1)
        )
        existing = await self.session.scalar(stmt)
        if existing is not None:
            return existing

        member_role = MemberRole(member_id=member_id, role_id=role_id)
        return await self.save_and_flush(member_role)
