"""
User GraphQL presentation module.
"""
from app.api.graphql.user.user_data_fetcher import user_query

USER_RESOLVERS = [user_query]

__all__ = [
    "USER_RESOLVERS",
    "user_query",
]
