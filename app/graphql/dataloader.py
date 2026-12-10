"""
Shared GraphQL DataLoader batching primitive.
Coalesces per-tick lookups into single batch queries, caches results per request,
and serializes DB access across concurrent loaders via a request-scoped lock.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Hashable, Mapping
from typing import Generic, TypeVar

from app.util.logger import log

K = TypeVar("K", bound=Hashable)
V = TypeVar("V")


class BatchLoader(Generic[K, V]):
    """
    Generic per-request DataLoader queue.

    Features:
    - Coalesces individual ID lookups queued during the same event-loop tick into one batch call.
    - Caches Futures per request so repeat lookups across ticks do not re-query the database.
    - Serializes batch execution using a shared request-scoped asyncio.Lock when provided,
      preventing concurrent AsyncSession usage across parallel DataLoaders.
    """

    def __init__(
        self,
        label: str,
        batch_fn: Callable[[list[K]], Awaitable[Mapping[K, V]]],
        default_factory: Callable[[], V],
        session_lock: asyncio.Lock | None = None,
    ) -> None:
        self._label = label
        self._batch_fn = batch_fn
        self._default_factory = default_factory
        self._session_lock = session_lock
        self._cache: dict[K, asyncio.Future[V]] = {}
        self._queue: list[tuple[K, asyncio.Future[V]]] = []
        self._scheduled = False


    async def load(self, key: K) -> V:
        """Return cached result for key or queue it for the next batched dispatch."""
        cached = self._cache.get(key)
        if cached is not None:
            return await cached

        loop = asyncio.get_running_loop()
        future: asyncio.Future[V] = loop.create_future()
        self._cache[key] = future
        self._queue.append((key, future))

        if not self._scheduled:
            self._scheduled = True
            loop.call_soon(self._dispatch)

        return await future


    def clear(self, key: K) -> None:
        """Evict a single key from the per-request cache."""
        self._cache.pop(key, None)


    def clear_all(self) -> None:
        """Clear all cached entries for this loader."""
        self._cache.clear()


    def _dispatch(self) -> None:
        queue = self._queue
        self._queue = []
        self._scheduled = False
        if queue:
            asyncio.create_task(self._execute(queue))


    async def _execute(self, queue: list[tuple[K, asyncio.Future[V]]]) -> None:
        keys = list(dict.fromkeys(key for key, _ in queue))
        log.info("Batch loading %s for ids: %s", self._label, keys)
        try:
            if self._session_lock is not None:
                async with self._session_lock:
                    results_by_key = await self._batch_fn(keys)
            else:
                results_by_key = await self._batch_fn(keys)

            for key, future in queue:
                if not future.done():
                    value = results_by_key[key] if key in results_by_key else self._default_factory()
                    future.set_result(value)
        except Exception as exc:
            log.error("Failed to batch load %s: %s", self._label, exc)
            for key, future in queue:
                if self._cache.get(key) is future:
                    self._cache.pop(key, None)
                if not future.done():
                    future.set_exception(exc)
