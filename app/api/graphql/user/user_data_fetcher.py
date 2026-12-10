"""
User data fetchers.
Provides GraphQL query resolvers for the User domain.
"""
from __future__ import annotations

from typing import Any

from ariadne import QueryType
from graphql import GraphQLResolveInfo
from questengine.registry import GraphConstants
from questengine.registry.types import User as UserGraphQL, UserPage, UserStatus

from app.service.user.factory import build_user_service
from app.util.logger import log

user_query = QueryType()


@user_query.field(GraphConstants.QUERY.User)
async def user(
    _obj: Any,
    info: GraphQLResolveInfo,
    id: str,
) -> UserGraphQL | None:
    """Retrieve security account status by user ID."""
    log.info("Received request to fetch user: %s", id)
    return await build_user_service().get_user(int(id))


@user_query.field(GraphConstants.QUERY.Users)
async def users(
    _obj: Any,
    info: GraphQLResolveInfo,
    status: str | None = None,
    pageRequest: dict[str, Any] | None = None,
) -> UserPage:
    """Paginated list of security user accounts."""
    parsed_status = UserStatus(status) if status is not None else None
    return await build_user_service().list_users(status=parsed_status, page_request=pageRequest)  # type: ignore
