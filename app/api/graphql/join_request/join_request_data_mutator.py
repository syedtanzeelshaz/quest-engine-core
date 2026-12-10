"""
JoinRequest data mutators (GraphQL mutation resolvers).
"""
from __future__ import annotations

from typing import Any

from ariadne import MutationType
from graphql import GraphQLResolveInfo
from questengine.registry import GraphConstants
from questengine.registry.types import (
    JoinRequest as JoinRequestGraphQL,
    JoinRequestCreateInput,
    JoinRequestDecision,
    JoinRequestReviewInput,
    MemberInviteInput,
)

from app.graphql.context import GraphQLContext
from app.service.join_request.factory import build_join_request_service
from app.util.logger import log

join_request_mutation = MutationType()


@join_request_mutation.field(GraphConstants.MUTATION.MemberInvite)
async def memberInvite(
    _obj: Any,
    info: GraphQLResolveInfo,
    input: dict[str, Any],
) -> JoinRequestGraphQL:
    """Invite a user by email to join an organization."""
    context: GraphQLContext = info.context
    log.info("Received request to invite email=%s to orgId=%s", input.get("email"), input.get("orgId"))
    input_dto = MemberInviteInput(**input)
    return await build_join_request_service().invite_member(input_dto, caller=context.caller)  # type: ignore


@join_request_mutation.field(GraphConstants.MUTATION.JoinRequestCreate)
async def joinRequestCreate(
    _obj: Any,
    info: GraphQLResolveInfo,
    input: dict[str, Any],
) -> JoinRequestGraphQL:
    """Apply to join an organization workspace as an individual member."""
    context: GraphQLContext = info.context
    log.info("Received joinRequestCreate for orgId=%s", input.get("orgId"))
    input_dto = JoinRequestCreateInput(**input)
    return await build_join_request_service().create_join_request(input_dto, caller=context.caller)  # type: ignore


@join_request_mutation.field(GraphConstants.MUTATION.JoinRequestReview)
async def joinRequestReview(
    _obj: Any,
    info: GraphQLResolveInfo,
    id: str,
    input: dict[str, Any],
) -> JoinRequestGraphQL:
    """Accept or reject a pending join request or invitation."""
    context: GraphQLContext = info.context
    log.info("Received joinRequestReview id=%s decision=%s", id, input.get("decision"))
    input_dto = JoinRequestReviewInput(decision=JoinRequestDecision(input["decision"]))
    return await build_join_request_service().review_join_request(
        int(id),
        input_dto,
        caller=context.caller,  # type: ignore
    )


@join_request_mutation.field(GraphConstants.MUTATION.JoinRequestCancel)
async def joinRequestCancel(
    _obj: Any,
    info: GraphQLResolveInfo,
    id: str,
) -> JoinRequestGraphQL:
    """Cancel a pending join request or invitation."""
    context: GraphQLContext = info.context
    log.info("Received joinRequestCancel id=%s", id)
    return await build_join_request_service().cancel_join_request(int(id), caller=context.caller)  # type: ignore
