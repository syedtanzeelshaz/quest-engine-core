from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.identity.join_request import JoinRequest, JoinRequestStatus, JoinRequestType
from app.repository.base import BaseRepository, SortOrder


class JoinRequestRepository(BaseRepository[JoinRequest]):
    """Data access repository for identity.join_request."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        super().__init__(JoinRequest, session)


    async def find_by_id_for_update(self, request_id: int) -> JoinRequest | None:
        """Fetch a join request row with an exclusive row-level lock for atomic transition."""
        stmt = (
            select(JoinRequest)
            .where(JoinRequest.id == request_id)
            .with_for_update()
            .limit(1)
        )
        return await self.session.scalar(stmt)


    async def find_pending_by_org_and_email(self, org_id: int, email: str) -> JoinRequest | None:
        """Find an existing PENDING request/invitation for the given organization and email."""
        stmt = (
            select(JoinRequest)
            .where(
                JoinRequest.org_id == org_id,
                func.lower(JoinRequest.email) == email.strip().lower(),
                JoinRequest.status == JoinRequestStatus.PENDING,
            )
            .limit(1)
        )
        return await self.session.scalar(stmt)


    async def auto_cancel_other_pending(self, email: str, exclude_id: int) -> list[JoinRequest]:
        """Auto-cancel all other PENDING requests/invitations for this email (Envers-audited)."""
        stmt = (
            select(JoinRequest)
            .where(
                func.lower(JoinRequest.email) == email.strip().lower(),
                JoinRequest.id != exclude_id,
                JoinRequest.status == JoinRequestStatus.PENDING,
            )
        )
        res = await self.session.scalars(stmt)
        others = list(res.all())
        for req in others:
            req.status = JoinRequestStatus.AUTO_CANCELLED
        if others:
            await self.session.flush()
        return others


    async def find_page_filtered(
        self,
        org_id: int | None = None,
        email: str | None = None,
        member_id: int | None = None,
        status: JoinRequestStatus | None = None,
        req_type: JoinRequestType | None = None,
        page_number: int = 0,
        page_size: int = 20,
        sort_by: ColumnElement | None = None,
        sort_order: SortOrder = SortOrder.DESC,
    ) -> tuple[list[JoinRequest], int]:
        """Fetch a paginated list of join requests optionally filtered by org, target user, status, or type."""
        filters: list[ColumnElement[bool]] = []
        if org_id is not None:
            filters.append(JoinRequest.org_id == org_id)
        if email is not None:
            filters.append(func.lower(JoinRequest.email) == email.strip().lower())
        if member_id is not None:
            filters.append(JoinRequest.member_id == member_id)
        if status is not None:
            filters.append(JoinRequest.status == status)
        if req_type is not None:
            filters.append(JoinRequest.type == req_type)

        return await self.find_page(
            *filters,
            page_number=page_number,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
        )
