"""
JoinRequest data fetchers.
Provides query and nested field resolvers for workspace invitations and join requests.
"""
from __future__ import annotations

from typing import Any

from ariadne import ObjectType, QueryType
from graphql import GraphQLResolveInfo
from questengine.registry import GraphConstants
from questengine.registry.types import (
    JoinRequest as JoinRequestGraphQL,
    JoinRequestFilters,
    JoinRequestPage,
    JoinRequestStatus,
    JoinRequestType,
    Member as MemberGraphQL,
    Organization as OrganizationGraphQL,
)

from app.api.graphql.member.member_data_loader import MemberDataLoader
from app.api.graphql.organization.organization_data_loader import OrganizationDataLoader
from app.graphql.context import GraphQLContext
from app.service.join_request.factory import build_join_request_service
from app.util.logger import log

join_request_query = QueryType()
join_request_type = ObjectType(GraphConstants.JOINREQUEST.TYPE_NAME)


@join_request_query.field(GraphConstants.QUERY.JoinRequest)
async def joinRequest(
    _obj: Any,
    info: GraphQLResolveInfo,
    id: str,
) -> JoinRequestGraphQL | None:
    """Retrieve a join request or invitation by ID."""
    context: GraphQLContext = info.context
    log.info("Received request to fetch joinRequest: %s", id)
    return await build_join_request_service().get_join_request(int(id), caller=context.caller)  # type: ignore


@join_request_query.field(GraphConstants.QUERY.JoinRequests)
async def joinRequests(
    _obj: Any,
    info: GraphQLResolveInfo,
    filters: dict[str, Any] | None = None,
) -> JoinRequestPage:
    """Paginated list of join requests and invitations."""
    context: GraphQLContext = info.context
    filters_dto = None
    if filters is not None:
        raw_status = filters.get("status")
        raw_type = filters.get("type")
        filters_dto = JoinRequestFilters(
            orgId=filters.get("orgId"),
            status=JoinRequestStatus(raw_status) if raw_status is not None else None,
            type=JoinRequestType(raw_type) if raw_type is not None else None,
            pageRequest=filters.get("pageRequest"),
        )
    return await build_join_request_service().list_join_requests(
        filters=filters_dto,
        caller=context.caller,  # type: ignore
    )


@join_request_type.field(GraphConstants.JOINREQUEST.Organization)
async def join_request_organization(
    parent: JoinRequestGraphQL,
    info: GraphQLResolveInfo,
) -> OrganizationGraphQL | None:
    """Batch-load the target Organization for a JoinRequest."""
    if parent.orgId is None:
        return None
    context: GraphQLContext = info.context
    loader = context.get_loader(
        "organization_data_loader",
        lambda: OrganizationDataLoader(session_lock=context.session_lock),
    )
    return await loader.load(int(parent.orgId))


@join_request_type.field(GraphConstants.JOINREQUEST.Member)
async def join_request_member(
    parent: JoinRequestGraphQL,
    info: GraphQLResolveInfo,
) -> MemberGraphQL | None:
    """Batch-load the candidate Member for a JoinRequest, if linked."""
    if parent.memberId is None:
        return None
    context: GraphQLContext = info.context
    loader = context.get_loader(
        "member_data_loader",
        lambda: MemberDataLoader(session_lock=context.session_lock),
    )
    return await loader.load(int(parent.memberId))
