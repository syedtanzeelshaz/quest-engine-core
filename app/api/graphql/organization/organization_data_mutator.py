"""
Organization data mutators (GraphQL mutation resolvers).
"""
from __future__ import annotations

from typing import Any

from ariadne import MutationType
from graphql import GraphQLResolveInfo
from questengine.registry import GraphConstants
from questengine.registry.types import (
    Organization as OrganizationGraphQL,
    OrganizationCreateInput,
    OrganizationUpdateInput,
)

from app.graphql.context import GraphQLContext
from app.service.organization.factory import build_organization_service
from app.util.logger import log

organization_mutation = MutationType()


@organization_mutation.field(GraphConstants.MUTATION.OrganizationCreate)
async def organizationCreate(
    _obj: Any,
    info: GraphQLResolveInfo,
    input: dict[str, Any],
) -> OrganizationGraphQL:
    """Create a new tenant organization workspace and promote owner to SUPER_ADMIN."""
    context: GraphQLContext = info.context
    log.info("Received request to create organization: %s", input.get("name"))
    input_dto = OrganizationCreateInput(**input)
    return await build_organization_service().create_organization(input_dto, caller=context.caller)  # type: ignore


@organization_mutation.field(GraphConstants.MUTATION.OrganizationUpdate)
async def organizationUpdate(
    _obj: Any,
    info: GraphQLResolveInfo,
    id: str,
    input: dict[str, Any],
) -> OrganizationGraphQL:
    """Update tenant organization workspace settings."""
    context: GraphQLContext = info.context
    log.info("Received request to update organization: %s", id)
    input_dto = OrganizationUpdateInput(**input)
    return await build_organization_service().update_organization(
        int(id),
        input_dto,
        caller=context.caller,  # type: ignore
    )
