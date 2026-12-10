"""
Organization domain mappers.
Transforms identity.organization domain models into authoritative GraphQL Organization dataclasses.
"""
from __future__ import annotations

from questengine.registry.types import Organization as OrganizationGraphQL

from app.model.identity.organization import Organization


class OrganizationMapper:
    """Transforms identity.organization models into GraphQL schema dataclasses."""

    @staticmethod
    def to_graphql(source: Organization | None) -> OrganizationGraphQL | None:
        """Map an Organization ORM entity to the generated GraphQL Organization dataclass."""
        if source is None:
            return None

        return OrganizationGraphQL(
            id=str(source.id),
            name=source.name,
            slug=source.slug,
            description=source.description,
            status=source.status,
        )


    @classmethod
    def to_graphql_list(cls, sources: list[Organization]) -> list[OrganizationGraphQL]:
        """Map a list of Organization ORM entities to GraphQL Organization dataclasses."""
        return [cls.to_graphql(org) for org in sources if org is not None]  # type: ignore
