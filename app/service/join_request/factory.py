"""
JoinRequest service factory.
Constructs JoinRequestService with repository dependencies.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.repository.identity.app_user_repo import AppUserRepository
from app.repository.identity.join_request_repo import JoinRequestRepository
from app.repository.identity.member_repo import MemberRepository
from app.repository.identity.member_role_repo import MemberRoleRepository
from app.repository.identity.organization_repo import OrganizationRepository
from app.repository.identity.role_repo import RoleRepository
from app.service.join_request.join_request_service import JoinRequestService


def build_join_request_service(session: AsyncSession | None = None) -> JoinRequestService:
    """Construct a JoinRequestService wired with repository dependencies."""
    return JoinRequestService(
        join_request_repo=JoinRequestRepository(session),
        org_repo=OrganizationRepository(session),
        member_repo=MemberRepository(session),
        user_repo=AppUserRepository(session),
        role_repo=RoleRepository(session),
        member_role_repo=MemberRoleRepository(session),
    )
