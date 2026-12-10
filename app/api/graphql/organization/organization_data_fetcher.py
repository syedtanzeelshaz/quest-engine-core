"""
Organization data fetchers.
Provides query and child field resolvers for Organization and Role operations.
"""
from __future__ import annotations

from typing import Any

from ariadne import ObjectType, QueryType
from graphql import GraphQLResolveInfo
from questengine.registry import GraphConstants
from questengine.registry.types import (
    Member as MemberGraphQL,
    Organization as OrganizationGraphQL,
    OrganizationPage,
    OrganizationStatus,
    Role as RoleGraphQL,
)

from app.api.graphql.member.member_data_loader import MemberDataLoader
from app.graphql.context import GraphQLContext
from app.service.organization.factory import build_organization_service
from app.util.logger import log

organization_query = QueryType()
organization_type = ObjectType(GraphConstants.ORGANIZATION.TYPE_NAME)


@organization_query.field(GraphConstants.QUERY.Organization)
async def organization(
    _obj: Any,
    info: GraphQLResolveInfo,
    id: str,
) -> OrganizationGraphQL | None:
    """Retrieve organization workspace details by ID."""
    context: GraphQLContext = info.context
    log.info("Received request to fetch organization: %s", id)
    return await build_organization_service().get_organization(int(id), caller=context.caller)


@organization_query.field(GraphConstants.QUERY.Organizations)
async def organizations(
    _obj: Any,
    info: GraphQLResolveInfo,
    status: str | None = None,
    pageRequest: dict[str, Any] | None = None,
) -> OrganizationPage:
    """Paginated list of organization workspaces (OPERATIONS)."""
    parsed_status = OrganizationStatus(status) if status is not None else None
    return await build_organization_service().list_organizations(
        status=parsed_status,
        page_request=pageRequest,  # type: ignore
    )


@organization_query.field(GraphConstants.QUERY.Role)
async def role(
    _obj: Any,
    info: GraphQLResolveInfo,
    id: str,
) -> RoleGraphQL | None:
    """Retrieve a role from the catalog by ID."""
    return await build_organization_service().get_role(int(id))


@organization_query.field(GraphConstants.QUERY.Roles)
async def roles(
    _obj: Any,
    info: GraphQLResolveInfo,
) -> list[RoleGraphQL]:
    """List available roles in the catalog."""
    return await build_organization_service().list_roles()


@organization_type.field(GraphConstants.ORGANIZATION.Members)
async def members(
    parent: OrganizationGraphQL,
    info: GraphQLResolveInfo,
) -> list[MemberGraphQL]:
    """Batch-load members belonging to this organization."""
    context: GraphQLContext = info.context
    loader = context.get_loader(
        "member_data_loader",
        lambda: MemberDataLoader(session_lock=context.session_lock),
    )
    return await loader.load_by_org_id(int(parent.id))
