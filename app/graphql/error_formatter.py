"""
GraphQL error formatter.
Translates domain exceptions into structured GraphQL errors with status and error codes.
"""
from __future__ import annotations

from typing import Any

from ariadne import format_error
from graphql import GraphQLError

from app.core.primitives.exceptions import (
    AccessDeniedError,
    AuthenticationRequiredError,
    InvalidInputError,
    InvalidStateError,
    JoinRequestConflictError,
    JoinRequestNotFoundError,
    MemberNotFoundError,
    OrganizationNotFoundError,
    OrganizationRequiredError,
    RoleNotFoundError,
    SlugAlreadyExistsError,
    UserNotFoundError,
)

_DOMAIN_EXCEPTION_MAP: tuple[tuple[type[Exception], str, int], ...] = (
    (AuthenticationRequiredError, "UNAUTHORIZED", 401),
    (AccessDeniedError, "FORBIDDEN", 403),
    (OrganizationRequiredError, "FORBIDDEN", 403),
    (UserNotFoundError, "NOT_FOUND", 404),
    (MemberNotFoundError, "NOT_FOUND", 404),
    (OrganizationNotFoundError, "NOT_FOUND", 404),
    (RoleNotFoundError, "NOT_FOUND", 404),
    (JoinRequestNotFoundError, "NOT_FOUND", 404),
    (SlugAlreadyExistsError, "CONFLICT", 409),
    (JoinRequestConflictError, "CONFLICT", 409),
    (InvalidStateError, "BAD_USER_INPUT", 400),
    (InvalidInputError, "BAD_USER_INPUT", 400),
)


def graphql_error_formatter(error: GraphQLError, debug: bool = False) -> dict[str, Any]:
    """Map domain exceptions raised inside resolvers to structured GraphQL error extensions."""
    formatted = format_error(error, debug)
    original = error.original_error

    if original is not None:
        for exc_type, code, status in _DOMAIN_EXCEPTION_MAP:
            if isinstance(original, exc_type):
                formatted["message"] = str(original)
                formatted["extensions"] = {
                    "code": code,
                    "status": status,
                }
                break

    return formatted
