"""
Organization data loader.
Encapsulates batch-loading operations for the Organization domain to eliminate N+1 queries.
"""
from __future__ import annotations

import asyncio
from collections.abc import Mapping

from questengine.registry.types import Organization as OrganizationGraphQL

from app.graphql.dataloader import BatchLoader
from app.service.organization.factory import build_organization_service


class OrganizationDataLoader:
    """
    Per-request DataLoader for the Organization domain.
    Batches organization lookups by orgId and by memberId.
    """

    def __init__(self, session_lock: asyncio.Lock | None = None) -> None:
        self._org_loader: BatchLoader[int, OrganizationGraphQL | None] = BatchLoader(
            label="organizations",
            batch_fn=self._fetch_orgs_batch,
            default_factory=lambda: None,
            session_lock=session_lock,
        )
        self._member_org_loader: BatchLoader[int, OrganizationGraphQL | None] = BatchLoader(
            label="member_organizations",
            batch_fn=self._fetch_orgs_for_members_batch,
            default_factory=lambda: None,
            session_lock=session_lock,
        )


    async def load(self, org_id: int) -> OrganizationGraphQL | None:
        """Batch-load an Organization by ID."""
        return await self._org_loader.load(org_id)


    async def load_by_member_id(self, member_id: int) -> OrganizationGraphQL | None:
        """Batch-load an Organization by member ID (for Member.organization)."""
        return await self._member_org_loader.load(member_id)


    @staticmethod
    async def _fetch_orgs_batch(org_ids: list[int]) -> Mapping[int, OrganizationGraphQL]:
        return await build_organization_service().get_organizations_batch(org_ids)


    @staticmethod
    async def _fetch_orgs_for_members_batch(member_ids: list[int]) -> Mapping[int, OrganizationGraphQL | None]:
        return await build_organization_service().get_organizations_for_members_batch(member_ids)
