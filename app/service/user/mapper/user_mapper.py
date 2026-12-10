"""
User domain mappers.
Transforms identity.app_user domain models into authoritative GraphQL User dataclasses.
"""
from __future__ import annotations

from questengine.registry.types import User as UserGraphQL

from app.model.identity.app_user import AppUser


class UserMapper:
    """Transforms identity.app_user models into GraphQL schema dataclasses."""

    @staticmethod
    def to_graphql(source: AppUser | None) -> UserGraphQL | None:
        """Map an AppUser ORM entity to the generated GraphQL User dataclass."""
        if source is None:
            return None

        return UserGraphQL(
            id=str(source.id),
            email=source.email,
            status=source.status,
        )


    @classmethod
    def to_graphql_list(cls, sources: list[AppUser]) -> list[UserGraphQL]:
        """Map a list of AppUser ORM entities to GraphQL User dataclasses."""
        return [cls.to_graphql(u) for u in sources if u is not None]  # type: ignore
