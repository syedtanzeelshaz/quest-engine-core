"""
Member domain service.
Handles member profile retrieval, validations, profile updates, and role resolution.
Directly accepts generated GraphQL inputs and returns generated GraphQL response types.
"""
from __future__ import annotations

from datetime import date

from questengine.registry.types import (
    Member as MemberGraphQL,
    MemberFilters,
    MemberPage,
    MemberStatus,
    MemberUpdateInput,
    Role as RoleGraphQL,
)

from app.core.primitives.exceptions import (
    AccessDeniedError,
    MemberNotFoundError,
    OrganizationRequiredError,
)
from app.model.identity.member import Member
from app.repository.identity.member_repo import MemberRepository
from app.repository.identity.role_repo import RoleRepository
from app.service.common.pagination import build_page_result, parse_page_request
from app.service.member.mapper import MemberMapper, RoleMapper
from app.service.user.models import CurrentUser
from app.util.logger import log

_MEMBER_SORT_COLUMNS = {
    "id": Member.id,
    "email": Member.email,
    "firstName": Member.first_name,
    "lastName": Member.last_name,
    "status": Member.status,
    "joinedAt": Member.joined_at,
}


class MemberService:
    """Service encapsulating member domain business logic."""

    def __init__(
        self,
        member_repo: MemberRepository,
        role_repo: RoleRepository | None = None,
    ) -> None:
        self.member_repo = member_repo
        self.role_repo = role_repo if role_repo is not None else RoleRepository()


    async def get_member(self, member_id: int) -> MemberGraphQL | None:
        """Fetch a member by member ID and map to GraphQL response type."""
        log.info("Fetching member profile for memberId: %d", member_id)

        member = await self.member_repo.find_by_id(member_id)
        if member is None:
            log.warning("Member not found for memberId: %d", member_id)
            return None

        return MemberMapper.to_graphql(member)


    async def get_members_batch(self, member_ids: list[int]) -> dict[int, MemberGraphQL]:
        """Batch-fetch members by IDs and map to GraphQL Member dataclasses."""
        log.info("Fetching batch of %d members for memberIds: %s", len(member_ids), member_ids)

        members = await self.member_repo.find_all_by_ids(member_ids)

        return {
            m.id: MemberMapper.to_graphql(m)  # type: ignore
            for m in members
            if m.id is not None
        }


    async def update_member(self, member_id: int, input_data: MemberUpdateInput) -> MemberGraphQL:
        """
        Update member profile fields using the authoritative MemberUpdateInput contract.
        Raises MemberNotFoundError if the member does not exist.
        """
        log.info("Updating profile details for memberId: %d", member_id)

        member = await self.member_repo.find_by_id(member_id)
        if member is None:
            log.error("Member not found for update, memberId: %d", member_id)
            raise MemberNotFoundError(f"Member with id {member_id} not found.")

        if input_data.firstName is not None:
            member.first_name = input_data.firstName.strip() or None

        if input_data.lastName is not None:
            member.last_name = input_data.lastName.strip() or None

        if input_data.phone is not None:
            member.phone = input_data.phone.strip() or None

        if input_data.country is not None:
            member.country = input_data.country.strip() or None

        if input_data.gender is not None:
            member.gender = input_data.gender.strip() or None

        if input_data.dateOfBirth is not None:
            if isinstance(input_data.dateOfBirth, str):
                member.date_of_birth = date.fromisoformat(input_data.dateOfBirth)
            elif isinstance(input_data.dateOfBirth, date):
                member.date_of_birth = input_data.dateOfBirth

        updated_member = await self.member_repo.save_and_flush(member)
        log.info("Successfully updated member profile for memberId: %d", member_id)

        return MemberMapper.to_graphql(updated_member)  # type: ignore


    async def get_roles_for_members_batch(self, member_ids: list[int]) -> dict[int, list[RoleGraphQL]]:
        """Batch-fetch roles for members and map to GraphQL Role dataclasses."""
        log.info("Fetching batch roles for %d members: %s", len(member_ids), member_ids)

        grouped_roles = await self.role_repo.find_roles_by_member_ids(member_ids)

        return {
            mid: RoleMapper.to_graphql_list(roles)
            for mid, roles in grouped_roles.items()
        }


    async def get_members_by_org_ids_batch(self, org_ids: list[int]) -> dict[int, list[MemberGraphQL]]:
        """Batch-fetch members grouped by organization ID."""
        log.info("Fetching batch members for orgIds: %s", org_ids)
        grouped = await self.member_repo.find_by_org_ids(org_ids)
        return {
            oid: MemberMapper.to_graphql_list(members)
            for oid, members in grouped.items()
        }


    async def list_members(
        self,
        filters: MemberFilters | None = None,
        caller: CurrentUser | None = None,
    ) -> MemberPage:
        """Fetch a paginated list of members optionally filtered by orgId and status."""
        org_id = int(filters.orgId) if filters and filters.orgId is not None else None
        status = filters.status if filters else None
        page_request = filters.pageRequest if filters else None

        if caller is not None and caller.is_customer:
            if caller.org_id is None:
                raise OrganizationRequiredError("An active organization is required to list members.")
            if org_id is not None and org_id != caller.org_id:
                raise AccessDeniedError("You can only list members of your own organization.")
            org_id = caller.org_id

        page_number, page_size, sort_col, sort_order = parse_page_request(
            page_request,
            sort_columns=_MEMBER_SORT_COLUMNS,
            default_sort=Member.id,
        )
        members, total_count = await self.member_repo.find_page_filtered(
            org_id=org_id,
            status=status,
            page_number=page_number,
            page_size=page_size,
            sort_by=sort_col,
            sort_order=sort_order,
        )
        items = MemberMapper.to_graphql_list(members)
        return MemberPage(
            items=items,
            pageResult=build_page_result(len(items), page_number, page_size, total_count),
        )
