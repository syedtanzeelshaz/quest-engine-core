"""
GraphQL presentation router.
Wires the authoritative schema, domain resolvers, context builder, and mounts the Ariadne ASGI app.
"""
from __future__ import annotations

from ariadne.asgi import GraphQL

from app.api.graphql.context_builder import build_graphql_context
from app.api.graphql.join_request import JOIN_REQUEST_RESOLVERS
from app.api.graphql.member import MEMBER_RESOLVERS
from app.api.graphql.organization import ORGANIZATION_RESOLVERS
from app.api.graphql.user import USER_RESOLVERS
from app.graphql.error_formatter import graphql_error_formatter
from app.graphql.schema import build_schema

# Compile authoritative schema with all registered domain resolvers
executable_schema = build_schema(
    *USER_RESOLVERS,
    *MEMBER_RESOLVERS,
    *JOIN_REQUEST_RESOLVERS,
    *ORGANIZATION_RESOLVERS,
)

# Initialize Ariadne ASGI GraphQL handler with per-request context builder & error formatter
graphql_app = GraphQL(
    schema=executable_schema,
    context_value=build_graphql_context,
    error_formatter=graphql_error_formatter,
)

__all__ = [
    "executable_schema",
    "graphql_app",
]
