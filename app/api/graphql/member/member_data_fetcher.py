"""
Member data fetchers.
Provides query and child field resolvers for Member domain operations.
"""
from __future__ import annotations

from typing import Any

from ariadne import ObjectType, QueryType
from graphql import GraphQLResolveInfo
from questengine.registry import GraphConstants
from questengine.registry.types import (
    Member as MemberGraphQL,
    MemberFilters,
    MemberPage,
    MemberStatus,
    Organization as OrganizationGraphQL,
    Role as RoleGraphQL,
)

from app.api.graphql.member.member_data_loader import MemberDataLoader
from app.api.graphql.organization.organization_data_loader import OrganizationDataLoader
from app.graphql.context import GraphQLContext
from app.service.member.factory import build_member_service
from app.util.logger import log

member_query = QueryType()
member_type = ObjectType(GraphConstants.MEMBER.TYPE_NAME)


@member_query.field(GraphConstants.QUERY.Member)
async def member(
    _obj: Any,
    info: GraphQLResolveInfo,
    id: str,
) -> MemberGraphQL | None:
    """Retrieve member by ID for customer or operations experience."""
    log.info("Received request to fetch member: %s", id)
    service = build_member_service()
    return await service.get_member(int(id))


@member_query.field(GraphConstants.QUERY.Members)
async def members(
    _obj: Any,
    info: GraphQLResolveInfo,
    filters: dict[str, Any] | None = None,
) -> MemberPage:
    """Paginated list of members filtered by organization or status."""
    context: GraphQLContext = info.context
    filters_dto = None
    if filters is not None:
        raw_status = filters.get("status")
        filters_dto = MemberFilters(
            orgId=filters.get("orgId"),
            status=MemberStatus(raw_status) if raw_status is not None else None,
            pageRequest=filters.get("pageRequest"),
        )
    return await build_member_service().list_members(filters=filters_dto, caller=context.caller)


@member_type.field(GraphConstants.MEMBER.Roles)
async def roles(
    parent: MemberGraphQL,
    info: GraphQLResolveInfo,
) -> list[RoleGraphQL]:
    """
    Child field resolver for Member.roles.
    Delegates to MemberDataLoader to batch role fetching across members and eliminate N+1 queries.
    """
    context: GraphQLContext = info.context
    loader = context.get_loader(
        "member_data_loader",
        lambda: MemberDataLoader(session_lock=context.session_lock),
    )
    return await loader.load_roles(int(parent.id))


@member_type.field(GraphConstants.MEMBER.Organization)
async def organization(
    parent: MemberGraphQL,
    info: GraphQLResolveInfo,
) -> OrganizationGraphQL | None:
    """Child field resolver for Member.organization (batched via OrganizationDataLoader)."""
    context: GraphQLContext = info.context
    loader = context.get_loader(
        "organization_data_loader",
        lambda: OrganizationDataLoader(session_lock=context.session_lock),
    )
    return await loader.load_by_member_id(int(parent.id))
