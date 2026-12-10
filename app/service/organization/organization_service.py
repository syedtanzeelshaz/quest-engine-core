"""
Organization domain service.
Handles workspace creation (upgrading INDIVIDUAL member to ORG_ACTIVE + SUPER_ADMIN),
updates, retrieval, pagination, and role catalog queries.
"""
from __future__ import annotations

import re
from datetime import UTC, datetime

from questengine.registry.types import (
    MemberStatus,
    Organization as OrganizationGraphQL,
    OrganizationCreateInput,
    OrganizationPage,
    OrganizationStatus,
    OrganizationUpdateInput,
    PageRequest,
    Role as RoleGraphQL,
)

from app.core.primitives.exceptions import (
    AccessDeniedError,
    InvalidInputError,
    InvalidStateError,
    MemberNotFoundError,
    OrganizationNotFoundError,
    RoleNotFoundError,
    SlugAlreadyExistsError,
)
from app.core.transaction import transactional
from app.model.identity.member import Member
from app.model.identity.organization import Organization
from app.repository.identity.join_request_repo import JoinRequestRepository
from app.repository.identity.member_repo import MemberRepository
from app.repository.identity.member_role_repo import MemberRoleRepository
from app.repository.identity.organization_repo import OrganizationRepository
from app.repository.identity.role_repo import RoleRepository
from app.service.common.pagination import build_page_result, parse_page_request
from app.service.member.mapper import RoleMapper
from app.service.organization.mapper import OrganizationMapper
from app.service.user.models import CurrentUser
from app.util.logger import log

_ORG_SORT_COLUMNS = {
    "id": Organization.id,
    "name": Organization.name,
    "slug": Organization.slug,
    "status": Organization.status,
    "createdAt": Organization.created_at,
}


def _normalize_slug(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", raw.strip().lower()).strip("-")
    if not slug or len(slug) > 100:
        raise InvalidInputError("Organization slug must be between 1 and 100 alphanumeric/hyphen characters.")
    return slug


class OrganizationService:
    """Service encapsulating organization workspace and role catalog business logic."""

    def __init__(
        self,
        org_repo: OrganizationRepository,
        member_repo: MemberRepository | None = None,
        role_repo: RoleRepository | None = None,
        member_role_repo: MemberRoleRepository | None = None,
        join_request_repo: JoinRequestRepository | None = None,
    ) -> None:
        self.org_repo = org_repo
        self.member_repo = member_repo if member_repo is not None else MemberRepository()
        self.role_repo = role_repo if role_repo is not None else RoleRepository()
        self.member_role_repo = member_role_repo if member_role_repo is not None else MemberRoleRepository()
        self.join_request_repo = join_request_repo if join_request_repo is not None else JoinRequestRepository()


    async def get_organization(self, org_id: int, caller: CurrentUser | None = None) -> OrganizationGraphQL | None:
        """Fetch an organization by ID (scoped to caller's org in CUSTOMER context)."""
        if caller is not None and caller.is_customer and caller.org_id != org_id:
            raise AccessDeniedError("You can only view your own organization.")

        org = await self.org_repo.find_by_id(org_id)
        return OrganizationMapper.to_graphql(org)


    async def get_organizations_batch(self, org_ids: list[int]) -> dict[int, OrganizationGraphQL]:
        """Batch-fetch organizations by IDs."""
        orgs = await self.org_repo.find_all_by_ids(org_ids)
        return {
            org.id: OrganizationMapper.to_graphql(org)  # type: ignore
            for org in orgs
            if org.id is not None
        }


    async def get_organizations_for_members_batch(
        self,
        member_ids: list[int],
    ) -> dict[int, OrganizationGraphQL | None]:
        """Batch-fetch organizations keyed by member_id for Member.organization resolution."""
        grouped = await self.org_repo.find_by_member_ids(member_ids)
        return {
            mid: OrganizationMapper.to_graphql(org)
            for mid, org in grouped.items()
        }


    async def list_organizations(
        self,
        status: OrganizationStatus | None = None,
        page_request: PageRequest | None = None,
    ) -> OrganizationPage:
        """Fetch a paginated list of organizations optionally filtered by status."""
        page_number, page_size, sort_col, sort_order = parse_page_request(
            page_request,
            sort_columns=_ORG_SORT_COLUMNS,
            default_sort=Organization.id,
        )
        orgs, total_count = await self.org_repo.find_page_filtered(
            status=status,
            page_number=page_number,
            page_size=page_size,
            sort_by=sort_col,
            sort_order=sort_order,
        )
        items = OrganizationMapper.to_graphql_list(orgs)
        return OrganizationPage(
            items=items,
            pageResult=build_page_result(len(items), page_number, page_size, total_count),
        )


    async def get_role(self, role_id: int) -> RoleGraphQL | None:
        """Fetch a single role by ID."""
        role = await self.role_repo.find_by_id(role_id)
        return RoleMapper.to_graphql(role)


    async def list_roles(self) -> list[RoleGraphQL]:
        """Fetch the role catalog ordered by ID."""
        roles = await self.role_repo.find_all_ordered()
        return RoleMapper.to_graphql_list(roles)


    @transactional
    async def create_organization(
        self,
        input_data: OrganizationCreateInput,
        caller: CurrentUser,
    ) -> OrganizationGraphQL:
        """
        Create a new organization and atomically onboard its founding owner as SUPER_ADMIN.
        Enforces the God Rule: the founding member must currently be in INDIVIDUAL mode (org_id is None).
        """
        name = input_data.name.strip()
        if not name:
            raise InvalidInputError("Organization name must not be blank.")

        slug = _normalize_slug(input_data.slug if input_data.slug else name)
        if await self.org_repo.exists_by_slug(slug):
            raise SlugAlreadyExistsError(f"Organization slug '{slug}' is already in use.")

        owner_member = await self._resolve_owner_member(caller, input_data.ownerMemberId)
        if owner_member.org_id is not None or owner_member.status != MemberStatus.INDIVIDUAL:
            raise InvalidStateError(
                "Only a member in INDIVIDUAL mode without an organization can create a new organization."
            )

        super_admin_role = await self.role_repo.find_by_name("SUPER_ADMIN")
        if super_admin_role is None:
            raise RoleNotFoundError("Seeded role 'SUPER_ADMIN' was not found.")

        description = input_data.description.strip() if input_data.description else None
        org = Organization(
            name=name,
            slug=slug,
            description=description or None,
            status=OrganizationStatus.ACTIVE,
        )
        org = await self.org_repo.save_and_flush(org)

        owner_member.org_id = org.id
        owner_member.status = MemberStatus.ORG_ACTIVE
        owner_member.joined_at = datetime.now(UTC)
        await self.member_repo.save_and_flush(owner_member)

        await self.member_role_repo.assign_role(owner_member.id, super_admin_role.id)
        await self.join_request_repo.auto_cancel_other_pending(owner_member.email, exclude_id=-1)

        log.info("Created organization id=%d slug=%s for memberId=%d", org.id, org.slug, owner_member.id)
        return OrganizationMapper.to_graphql(org)  # type: ignore


    @transactional
    async def update_organization(
        self,
        org_id: int,
        input_data: OrganizationUpdateInput,
        caller: CurrentUser,
    ) -> OrganizationGraphQL:
        """Update organization workspace settings."""
        if caller.is_customer and caller.org_id != org_id:
            raise AccessDeniedError("You can only update your own organization.")

        org = await self.org_repo.find_by_id(org_id)
        if org is None:
            raise OrganizationNotFoundError(f"Organization with id {org_id} not found.")

        if input_data.name is not None:
            name = input_data.name.strip()
            if not name:
                raise InvalidInputError("Organization name must not be blank.")
            org.name = name

        if input_data.slug is not None:
            new_slug = _normalize_slug(input_data.slug)
            if new_slug != org.slug and await self.org_repo.exists_by_slug(new_slug):
                raise SlugAlreadyExistsError(f"Organization slug '{new_slug}' is already in use.")
            org.slug = new_slug

        if input_data.description is not None:
            org.description = input_data.description.strip() or None

        if input_data.status is not None:
            org.status = input_data.status

        updated = await self.org_repo.save_and_flush(org)
        log.info("Updated organization id=%d", org_id)
        return OrganizationMapper.to_graphql(updated)  # type: ignore


    async def _resolve_owner_member(
        self,
        caller: CurrentUser,
        owner_member_id: str | None,
    ) -> Member:
        if caller.is_operations:
            if not owner_member_id:
                raise InvalidInputError("ownerMemberId is required when creating an organization from OPERATIONS.")
            member = await self.member_repo.find_by_id(int(owner_member_id))
        else:
            if owner_member_id is not None and caller.member_id != int(owner_member_id):
                raise AccessDeniedError("Customer callers can only create an organization for themselves.")
            member = (
                await self.member_repo.find_by_id(caller.member_id)
                if caller.member_id is not None
                else await self.member_repo.find_by_user_id(caller.id)
            )

        if member is None:
            raise MemberNotFoundError("Founding member profile not found.")
        return member
