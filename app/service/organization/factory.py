"""
Organization service factory.
Constructs OrganizationService with repository dependencies.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.repository.identity.join_request_repo import JoinRequestRepository
from app.repository.identity.member_repo import MemberRepository
from app.repository.identity.member_role_repo import MemberRoleRepository
from app.repository.identity.organization_repo import OrganizationRepository
from app.repository.identity.role_repo import RoleRepository
from app.service.organization.organization_service import OrganizationService


def build_organization_service(session: AsyncSession | None = None) -> OrganizationService:
    """Construct an OrganizationService wired with repository dependencies."""
    return OrganizationService(
        org_repo=OrganizationRepository(session),
        member_repo=MemberRepository(session),
        role_repo=RoleRepository(session),
        member_role_repo=MemberRoleRepository(session),
        join_request_repo=JoinRequestRepository(session),
    )
