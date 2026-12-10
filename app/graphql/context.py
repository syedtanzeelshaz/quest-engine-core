"""
GraphQL per-request execution context.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar
from starlette.requests import Request

from app.core.primitives.enums import Experience
from app.service.user.models import CurrentUser

T = TypeVar("T")


@dataclass
class GraphQLContext:
    """
    Per-request execution context accessible across all GraphQL resolvers and directives.
    Delegates identity, experience, and permissions directly to the CurrentUser principal.
    Caches per-request DataLoaders and provides a shared session lock for concurrent loaders.
    """
    request: Request
    caller: CurrentUser | None = None
    loaders: dict[str, Any] = field(default_factory=dict)
    session_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


    @property
    def is_authenticated(self) -> bool:
        """Check if request contains an active authenticated caller."""
        return self.caller is not None and self.caller.is_active


    @property
    def experience(self) -> Experience:
        """Active experience context from caller or defaults to CUSTOMER."""
        return self.caller.experience if self.caller else Experience.CUSTOMER


    @property
    def permissions(self) -> set[str]:
        """Assigned permissions from caller principal."""
        return self.caller.permissions if self.caller else set()


    def get_loader(self, key: str, factory: Callable[[], T]) -> T:
        """Retrieve or lazily instantiate a per-request DataLoader instance."""
        if key not in self.loaders:
            self.loaders[key] = factory()
        return self.loaders[key]
