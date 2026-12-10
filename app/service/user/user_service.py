"""
User query domain service.
Handles security account retrieval and paginated listing for GraphQL presentation resolvers.
"""
from __future__ import annotations

from questengine.registry.types import (
    PageRequest,
    User as UserGraphQL,
    UserPage,
    UserStatus,
)

from app.model.identity.app_user import AppUser
from app.repository.identity.app_user_repo import AppUserRepository
from app.service.common.pagination import build_page_result, parse_page_request
from app.service.user.mapper import UserMapper
from app.util.logger import log

_USER_SORT_COLUMNS = {
    "id": AppUser.id,
    "email": AppUser.email,
    "status": AppUser.status,
    "createdAt": AppUser.created_at,
}


class UserService:
    """Domain service for querying identity.app_user entities."""

    def __init__(self, user_repo: AppUserRepository) -> None:
        self._user_repo = user_repo


    async def get_user(self, user_id: int) -> UserGraphQL | None:
        """Fetch an AppUser by ID and map to GraphQL User dataclass."""
        log.info("Fetching user for userId: %d", user_id)
        user = await self._user_repo.find_by_id(user_id)
        return UserMapper.to_graphql(user)


    async def list_users(
        self,
        status: UserStatus | None = None,
        page_request: PageRequest | None = None,
    ) -> UserPage:
        """Fetch a paginated list of users optionally filtered by status."""
        page_number, page_size, sort_col, sort_order = parse_page_request(
            page_request,
            sort_columns=_USER_SORT_COLUMNS,
            default_sort=AppUser.id,
        )
        users, total_count = await self._user_repo.find_page_filtered(
            status=status,
            page_number=page_number,
            page_size=page_size,
            sort_by=sort_col,
            sort_order=sort_order,
        )
        items = UserMapper.to_graphql_list(users)
        return UserPage(
            items=items,
            pageResult=build_page_result(len(items), page_number, page_size, total_count),
        )
