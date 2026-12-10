"""
JoinRequest domain service.
Manages organization invitations, individual join applications, atomic acceptance with
God Rule auto-cancellation, rejection, and withdrawal.
"""
from __future__ import annotations

from datetime import UTC, datetime

from questengine.registry.types import (
    JoinRequest as JoinRequestGraphQL,
    JoinRequestCreateInput,
    JoinRequestDecision,
    JoinRequestFilters,
    JoinRequestPage,
    JoinRequestReviewInput,
    MemberInviteInput,
    MemberStatus,
    OrganizationStatus,
)

from app.core.primitives.exceptions import (
    AccessDeniedError,
    InvalidInputError,
    InvalidStateError,
    JoinRequestConflictError,
    JoinRequestNotFoundError,
    MemberNotFoundError,
    OrganizationNotFoundError,
    RoleNotFoundError,
    UserNotFoundError,
)
from app.core.transaction import transactional
from app.model.identity.join_request import JoinRequest, JoinRequestStatus, JoinRequestType
from app.repository.identity.app_user_repo import AppUserRepository
from app.repository.identity.join_request_repo import JoinRequestRepository
from app.repository.identity.member_repo import MemberRepository
from app.repository.identity.member_role_repo import MemberRoleRepository
from app.repository.identity.organization_repo import OrganizationRepository
from app.repository.identity.role_repo import RoleRepository
from app.repository.base import SortOrder
from app.service.common.pagination import build_page_result, parse_page_request
from app.service.join_request.mapper import JoinRequestMapper
from app.service.user.models import CurrentUser
from app.util.logger import log

_JOIN_REQUEST_SORT_COLUMNS = {
    "id": JoinRequest.id,
    "status": JoinRequest.status,
    "type": JoinRequest.type,
    "createdAt": JoinRequest.created_at,
    "reviewedAt": JoinRequest.reviewed_at,
}


class JoinRequestService:
    """Service encapsulating organization invitation and join-request workflows."""

    def __init__(
        self,
        join_request_repo: JoinRequestRepository,
        org_repo: OrganizationRepository | None = None,
        member_repo: MemberRepository | None = None,
        user_repo: AppUserRepository | None = None,
        role_repo: RoleRepository | None = None,
        member_role_repo: MemberRoleRepository | None = None,
    ) -> None:
        self.join_request_repo = join_request_repo
        self.org_repo = org_repo if org_repo is not None else OrganizationRepository()
        self.member_repo = member_repo if member_repo is not None else MemberRepository()
        self.user_repo = user_repo if user_repo is not None else AppUserRepository()
        self.role_repo = role_repo if role_repo is not None else RoleRepository()
        self.member_role_repo = member_role_repo if member_role_repo is not None else MemberRoleRepository()


    async def get_join_request(
        self,
        request_id: int,
        caller: CurrentUser,
    ) -> JoinRequestGraphQL | None:
        """Fetch a join request by ID with visibility enforcement."""
        req = await self.join_request_repo.find_by_id(request_id)
        if req is None:
            return None

        if caller.is_customer:
            is_org_manager = (
                caller.org_id == req.org_id
                and caller.has_permission("manage.customer.join-request")
            )
            is_owner = (
                req.email.lower() == caller.email.lower()
                or (caller.member_id is not None and req.member_id == caller.member_id)
            )
            if not is_org_manager and not is_owner:
                raise AccessDeniedError("You do not have permission to view this join request.")

        return JoinRequestMapper.to_graphql(req)


    async def list_join_requests(
        self,
        filters: JoinRequestFilters | None,
        caller: CurrentUser,
    ) -> JoinRequestPage:
        """
        Fetch paginated join requests/invitations.
        - OPERATIONS: can query any orgId or all requests.
        - CUSTOMER with orgId filter: requires manage.customer.join-request on caller's org.
        - CUSTOMER without orgId filter: scoped strictly to caller's own email.
        """
        org_id = int(filters.orgId) if filters and filters.orgId is not None else None
        status = JoinRequestStatus(filters.status.value) if filters and filters.status is not None else None
        req_type = JoinRequestType(filters.type.value) if filters and filters.type is not None else None
        page_request = filters.pageRequest if filters else None

        email_scope: str | None = None
        if caller.is_customer:
            if org_id is not None:
                if caller.org_id != org_id or not caller.has_permission("manage.customer.join-request"):
                    raise AccessDeniedError("Insufficient permissions to view join requests for this organization.")
            else:
                email_scope = caller.email.lower()

        page_number, page_size, sort_col, sort_order = parse_page_request(
            page_request,
            sort_columns=_JOIN_REQUEST_SORT_COLUMNS,
            default_sort=JoinRequest.id,
            default_order=SortOrder.DESC,
        )
        rows, total_count = await self.join_request_repo.find_page_filtered(
            org_id=org_id,
            email=email_scope,
            status=status,
            req_type=req_type,
            page_number=page_number,
            page_size=page_size,
            sort_by=sort_col,
            sort_order=sort_order,
        )
        items = JoinRequestMapper.to_graphql_list(rows)
        return JoinRequestPage(
            items=items,
            pageResult=build_page_result(len(items), page_number, page_size, total_count),
        )


    @transactional
    async def invite_member(
        self,
        input_data: MemberInviteInput,
        caller: CurrentUser,
    ) -> JoinRequestGraphQL:
        """Invite a user (existing INDIVIDUAL or pre-registration email) to join an organization."""
        org_id = int(input_data.orgId)
        email = input_data.email.strip().lower()
        if not email or "@" not in email:
            raise InvalidInputError("A valid email address is required for invitation.")

        if caller.is_customer and caller.org_id != org_id:
            raise AccessDeniedError("You can only invite members to your own organization.")

        org = await self.org_repo.find_by_id(org_id)
        if org is None:
            raise OrganizationNotFoundError(f"Organization with id {org_id} not found.")
        if org.status != OrganizationStatus.ACTIVE:
            raise InvalidStateError("Cannot invite members to an inactive organization.")

        existing_pending = await self.join_request_repo.find_pending_by_org_and_email(org_id, email)
        if existing_pending is not None:
            raise JoinRequestConflictError(
                f"A pending join request or invitation already exists for '{email}' in this organization."
            )

        target_member_id: int | None = None
        existing_user = await self.user_repo.find_by_email(email)
        if existing_user is not None:
            existing_member = await self.member_repo.find_by_user_id(existing_user.id)
            if existing_member is not None:
                if existing_member.org_id is not None or existing_member.status != MemberStatus.INDIVIDUAL:
                    raise JoinRequestConflictError("User already belongs to an organization.")
                target_member_id = existing_member.id

        req = JoinRequest(
            org_id=org_id,
            email=email,
            member_id=target_member_id,
            initiator_member_id=caller.member_id,
            type=JoinRequestType.INVITATION,
            status=JoinRequestStatus.PENDING,
            message=input_data.message.strip() if input_data.message else None,
        )
        req = await self.join_request_repo.save_and_flush(req)
        log.info("Created invitation id=%d for email=%s to orgId=%d", req.id, email, org_id)
        return JoinRequestMapper.to_graphql(req)  # type: ignore


    @transactional
    async def create_join_request(
        self,
        input_data: JoinRequestCreateInput,
        caller: CurrentUser,
    ) -> JoinRequestGraphQL:
        """Create a USER_REQUEST application from an INDIVIDUAL member to join an organization."""
        org_id = int(input_data.orgId)
        org = await self.org_repo.find_by_id(org_id)
        if org is None:
            raise OrganizationNotFoundError(f"Organization with id {org_id} not found.")
        if org.status != OrganizationStatus.ACTIVE:
            raise InvalidStateError("Cannot request to join an inactive organization.")

        member = (
            await self.member_repo.find_by_id(caller.member_id)
            if caller.member_id is not None
            else await self.member_repo.find_by_user_id(caller.id)
        )
        if member is None:
            raise MemberNotFoundError("Caller member profile not found.")
        if member.org_id is not None or member.status != MemberStatus.INDIVIDUAL:
            raise JoinRequestConflictError("Only INDIVIDUAL members without an organization can apply to join.")

        existing_pending = await self.join_request_repo.find_pending_by_org_and_email(org_id, caller.email)
        if existing_pending is not None:
            raise JoinRequestConflictError("You already have a pending request or invitation for this organization.")

        req = JoinRequest(
            org_id=org_id,
            email=caller.email.lower(),
            member_id=member.id,
            initiator_member_id=member.id,
            type=JoinRequestType.USER_REQUEST,
            status=JoinRequestStatus.PENDING,
            message=input_data.message.strip() if input_data.message else None,
        )
        req = await self.join_request_repo.save_and_flush(req)
        log.info("Created join request id=%d from memberId=%d to orgId=%d", req.id, member.id, org_id)
        return JoinRequestMapper.to_graphql(req)  # type: ignore


    @transactional
    async def review_join_request(
        self,
        request_id: int,
        input_data: JoinRequestReviewInput,
        caller: CurrentUser,
    ) -> JoinRequestGraphQL:
        """
        Accept or reject a PENDING join request or invitation.
        - USER_REQUEST: reviewed by org manager (or OPERATIONS).
        - INVITATION: accepted/rejected by the invited user (or rejected by org manager / OPERATIONS).
        - On ACCEPT: binds member to org, assigns STAFF role, and auto-cancels all other pending requests.
        """
        req = await self.join_request_repo.find_by_id_for_update(request_id)
        if req is None:
            raise JoinRequestNotFoundError(f"Join request with id {request_id} not found.")
        if req.status != JoinRequestStatus.PENDING:
            raise InvalidStateError(f"Join request {request_id} is already {req.status}.")

        self._authorize_review(req, input_data.decision, caller)

        if input_data.decision == JoinRequestDecision.REJECT:
            req.status = JoinRequestStatus.REJECTED
            req.reviewed_by_member_id = caller.member_id
            req.reviewed_at = datetime.now(UTC)
            updated = await self.join_request_repo.save_and_flush(req)
            log.info("Rejected join request id=%d", request_id)
            return JoinRequestMapper.to_graphql(updated)  # type: ignore

        user = await self.user_repo.find_by_email(req.email)
        if user is None:
            raise UserNotFoundError(f"User '{req.email}' must register before accepting.")

        member = await self.member_repo.find_by_user_id(user.id)
        if member is None:
            raise MemberNotFoundError(f"Member profile for '{req.email}' not found.")
        if member.org_id is not None or member.status != MemberStatus.INDIVIDUAL:
            raise JoinRequestConflictError("Candidate already belongs to an organization.")

        org = await self.org_repo.find_by_id(req.org_id)
        if org is None or org.status != OrganizationStatus.ACTIVE:
            raise InvalidStateError("Target organization is no longer active.")

        staff_role = await self.role_repo.find_by_name("STAFF")
        if staff_role is None:
            raise RoleNotFoundError("Seeded role 'STAFF' was not found.")

        member.org_id = req.org_id
        member.status = MemberStatus.ORG_ACTIVE
        member.joined_at = datetime.now(UTC)
        await self.member_repo.save_and_flush(member)

        await self.member_role_repo.assign_role(member.id, staff_role.id)

        req.status = JoinRequestStatus.ACCEPTED
        req.member_id = member.id
        req.reviewed_by_member_id = caller.member_id
        req.reviewed_at = datetime.now(UTC)
        updated = await self.join_request_repo.save_and_flush(req)

        cancelled = await self.join_request_repo.auto_cancel_other_pending(
            email=req.email,
            exclude_id=req.id,
        )
        log.info(
            "Accepted join request id=%d for memberId=%d orgId=%d (auto-cancelled %d others)",
            req.id,
            member.id,
            req.org_id,
            len(cancelled),
        )
        return JoinRequestMapper.to_graphql(updated)  # type: ignore


    @transactional
    async def cancel_join_request(
        self,
        request_id: int,
        caller: CurrentUser,
    ) -> JoinRequestGraphQL:
        """Withdraw a PENDING join request or invitation."""
        req = await self.join_request_repo.find_by_id_for_update(request_id)
        if req is None:
            raise JoinRequestNotFoundError(f"Join request with id {request_id} not found.")
        if req.status != JoinRequestStatus.PENDING:
            raise InvalidStateError(f"Join request {request_id} is already {req.status}.")

        if caller.is_customer:
            is_initiator = caller.member_id is not None and req.initiator_member_id == caller.member_id
            is_org_manager = (
                caller.org_id == req.org_id
                and caller.has_permission("manage.customer.join-request")
            )
            if not is_initiator and not is_org_manager:
                raise AccessDeniedError("You do not have permission to cancel this join request.")

        req.status = JoinRequestStatus.CANCELLED
        req.reviewed_by_member_id = caller.member_id
        req.reviewed_at = datetime.now(UTC)
        updated = await self.join_request_repo.save_and_flush(req)
        log.info("Cancelled join request id=%d", request_id)
        return JoinRequestMapper.to_graphql(updated)  # type: ignore


    @staticmethod
    def _authorize_review(
        req: JoinRequest,
        decision: JoinRequestDecision,
        caller: CurrentUser,
    ) -> None:
        if caller.is_operations:
            return

        if req.type == JoinRequestType.USER_REQUEST:
            if caller.org_id != req.org_id or not caller.has_permission("manage.customer.join-request"):
                raise AccessDeniedError("Only an organization manager can review join requests.")
            return

        is_invitee = req.email.lower() == caller.email.lower()
        if is_invitee:
            return

        is_org_manager = (
            caller.org_id == req.org_id
            and caller.has_permission("manage.customer.join-request")
        )
        if decision == JoinRequestDecision.REJECT and is_org_manager:
            return

        raise AccessDeniedError("Only the invited user can accept this invitation.")
