"""
Member data loader.
Encapsulates batch-loading operations for the Member domain to eliminate N+1 queries.
"""
from __future__ import annotations

import asyncio
from collections.abc import Mapping

from questengine.registry.types import Member as MemberGraphQL, Role as RoleGraphQL

from app.graphql.dataloader import BatchLoader
from app.service.member.factory import build_member_service


class MemberDataLoader:
    """
    Per-request DataLoader for the Member domain.
    Batches member and child entity lookups per event-loop tick to eliminate N+1 query patterns.
    """

    def __init__(self, session_lock: asyncio.Lock | None = None) -> None:
        self._member_loader: BatchLoader[int, MemberGraphQL | None] = BatchLoader(
            label="members",
            batch_fn=self._fetch_members_batch,
            default_factory=lambda: None,
            session_lock=session_lock,
        )
        self._roles_loader: BatchLoader[int, list[RoleGraphQL]] = BatchLoader(
            label="roles",
            batch_fn=self._fetch_roles_batch,
            default_factory=list,
            session_lock=session_lock,
        )
        self._org_members_loader: BatchLoader[int, list[MemberGraphQL]] = BatchLoader(
            label="org_members",
            batch_fn=self._fetch_org_members_batch,
            default_factory=list,
            session_lock=session_lock,
        )


    async def load(self, member_id: int) -> MemberGraphQL | None:
        """Batch-load a Member by ID, eliminating N+1 queries across parent/foreign-key lookups."""
        return await self._member_loader.load(member_id)


    async def load_roles(self, member_id: int) -> list[RoleGraphQL]:
        """Batch-load assigned roles for a Member, eliminating N+1 queries when resolving member.roles."""
        return await self._roles_loader.load(member_id)


    async def load_by_org_id(self, org_id: int) -> list[MemberGraphQL]:
        """Batch-load members belonging to an Organization (for Organization.members)."""
        return await self._org_members_loader.load(org_id)


    def clear_member(self, member_id: int) -> None:
        """Evict a cached member entry if mutated during the same request."""
        self._member_loader.clear(member_id)


    def clear_roles(self, member_id: int) -> None:
        """Evict cached roles for a member if role assignments change during the same request."""
        self._roles_loader.clear(member_id)


    @staticmethod
    async def _fetch_members_batch(member_ids: list[int]) -> Mapping[int, MemberGraphQL]:
        return await build_member_service().get_members_batch(member_ids)


    @staticmethod
    async def _fetch_roles_batch(member_ids: list[int]) -> Mapping[int, list[RoleGraphQL]]:
        return await build_member_service().get_roles_for_members_batch(member_ids)


    @staticmethod
    async def _fetch_org_members_batch(org_ids: list[int]) -> Mapping[int, list[MemberGraphQL]]:
        return await build_member_service().get_members_by_org_ids_batch(org_ids)
