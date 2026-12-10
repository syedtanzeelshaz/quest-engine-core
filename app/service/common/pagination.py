"""
Shared pagination helpers for GraphQL list services.
Translates PageRequest inputs into repository pagination parameters and builds PageResult DTOs.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from questengine.registry.types import PageRequest, PageResult, SortOrder as GraphQLSortOrder
from sqlalchemy import ColumnElement

from app.repository.base import SortOrder


def parse_page_request(
    page_request: PageRequest | Mapping[str, Any] | None,
    sort_columns: Mapping[str, ColumnElement],
    default_sort: ColumnElement | None = None,
    default_order: SortOrder = SortOrder.ASC,
) -> tuple[int, int, ColumnElement | None, SortOrder]:
    """Extract (page_number, page_size, sort_col, sort_order) from a PageRequest."""
    if page_request is None:
        return 0, 20, default_sort, default_order

    if isinstance(page_request, Mapping):
        raw_page = page_request.get("pageNumber")
        raw_size = page_request.get("pageSize")
        raw_sort = page_request.get("sort") or []
    else:
        raw_page = page_request.pageNumber
        raw_size = page_request.pageSize
        raw_sort = page_request.sort or []

    page_number = max(0, int(raw_page)) if raw_page is not None else 0
    page_size = max(1, min(int(raw_size), 100)) if raw_size is not None else 20

    sort_col = default_sort
    sort_order = default_order

    if raw_sort:
        first_sort = raw_sort[0]
        order_by = first_sort.get("orderBy") if isinstance(first_sort, Mapping) else first_sort.orderBy
        order_dir = first_sort.get("order") if isinstance(first_sort, Mapping) else first_sort.order

        if order_by and order_by in sort_columns:
            sort_col = sort_columns[order_by]
        if order_dir in (GraphQLSortOrder.DESC, "DESC", "desc"):
            sort_order = SortOrder.DESC
        elif order_dir in (GraphQLSortOrder.ASC, "ASC", "asc"):
            sort_order = SortOrder.ASC

    return page_number, page_size, sort_col, sort_order


def build_page_result(
    items_count: int,
    page_number: int,
    page_size: int,
    total_count: int,
) -> PageResult:
    """Build a GraphQL PageResult dataclass from query totals."""
    total_pages = math.ceil(total_count / page_size) if total_count > 0 else 0
    return PageResult(
        count=items_count,
        pageSize=page_size,
        pageNumber=page_number,
        totalCount=total_count,
        totalPages=total_pages,
    )
