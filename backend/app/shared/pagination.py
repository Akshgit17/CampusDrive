import math
from typing import List, TypeVar
from fastapi import Query
from pydantic import BaseModel, Field

from app.shared.serializers import PaginatedResponse, PaginationMeta

T = TypeVar("T")


class PaginationParams(BaseModel):
    page: int = Field(default=1, ge=1, description="Page number starting from 1")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page (max 100)")


def create_paginated_response(
    items: List[T],
    total_records: int,
    page: int,
    page_size: int,
) -> PaginatedResponse[T]:
    total_pages = math.ceil(total_records / page_size) if total_records > 0 else 1
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_records=total_records,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_prev=page > 1,
        ),
    )