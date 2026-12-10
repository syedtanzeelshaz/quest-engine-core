"""
Organization GraphQL presentation module.
"""
from app.api.graphql.organization.organization_data_fetcher import (
    organization_query,
    organization_type,
)
from app.api.graphql.organization.organization_data_loader import OrganizationDataLoader
from app.api.graphql.organization.organization_data_mutator import organization_mutation

ORGANIZATION_RESOLVERS = [
    organization_query,
    organization_type,
    organization_mutation,
]

__all__ = [
    "ORGANIZATION_RESOLVERS",
    "OrganizationDataLoader",
    "organization_mutation",
    "organization_query",
    "organization_type",
]
