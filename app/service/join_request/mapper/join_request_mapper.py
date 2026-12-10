"""
JoinRequest domain mappers.
Transforms identity.join_request models into authoritative GraphQL JoinRequest dataclasses.
"""
from __future__ import annotations

from questengine.registry.types import (
    JoinRequest as JoinRequestGraphQL,
    JoinRequestStatus as JoinRequestStatusGraphQL,
    JoinRequestType as JoinRequestTypeGraphQL,
)

from app.model.identity.join_request import JoinRequest


class JoinRequestMapper:
    """Transforms identity.join_request models into GraphQL schema dataclasses."""

    @staticmethod
    def to_graphql(source: JoinRequest | None) -> JoinRequestGraphQL | None:
        """Map a JoinRequest ORM entity to the generated GraphQL JoinRequest dataclass."""
        if source is None:
            return None

        req_type = (
            JoinRequestTypeGraphQL(source.type.value if hasattr(source.type, "value") else source.type)
            if source.type is not None
            else None
        )
        req_status = (
            JoinRequestStatusGraphQL(source.status.value if hasattr(source.status, "value") else source.status)
            if source.status is not None
            else None
        )

        return JoinRequestGraphQL(
            id=str(source.id),
            orgId=str(source.org_id),
            email=source.email,
            memberId=str(source.member_id) if source.member_id is not None else None,
            initiatorMemberId=(
                str(source.initiator_member_id) if source.initiator_member_id is not None else None
            ),
            type=req_type,
            status=req_status,
            message=source.message,
            reviewedByMemberId=(
                str(source.reviewed_by_member_id) if source.reviewed_by_member_id is not None else None
            ),
            reviewedAt=source.reviewed_at,
            createdAt=source.created_at,
        )


    @classmethod
    def to_graphql_list(cls, sources: list[JoinRequest]) -> list[JoinRequestGraphQL]:
        """Map a list of JoinRequest ORM entities to GraphQL JoinRequest dataclasses."""
        return [cls.to_graphql(item) for item in sources if item is not None]  # type: ignore
