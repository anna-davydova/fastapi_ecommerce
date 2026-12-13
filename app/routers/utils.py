from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import Mapped
from typing import Any, TypeVar

from app.database import Base
from app.models.categories import Category as CategoryModel
from app.models.products import Product as ProductModel
from app.models.reviews import Review as ReviewModel

ModelType = TypeVar("ModelType", bound=Base)


async def get_active_obj(
        value: Any,
        model: type[ModelType],
        column: Mapped[Any],
        db: AsyncSession
) -> Base | None:
    """Return an active database object by the given value, or None if not found."""
    stmt = select(model).where(column == value,
                               model.is_active == True)
    result = await db.scalar(stmt)
    return result


async def get_category_obj(value: Any, db: AsyncSession) -> ModelType | None:
    """Return an active category by its ID, or None if not found."""
    result = await get_active_obj(
        value=value,
        model=CategoryModel,
        column=CategoryModel.id,
        db=db
    )
    return result


async def get_product_obj(value: Any, db: AsyncSession) -> ModelType | None:
    """Return an active product by its ID, or None if not found."""
    result = await get_active_obj(
        value=value,
        model=ProductModel,
        column=ProductModel.id,
        db=db
    )
    return result


async def update_product_rating(product_id: int, db: AsyncSession) -> None:
    """Update product rating after adding a new review"""
    product = await db.get(ProductModel, product_id)
    stmt_rating = select(func.avg(ReviewModel.grade)).where(ReviewModel.product_id == product_id,
                                                            ReviewModel.is_active == True)
    rating = await db.scalar(stmt_rating)
    product.rating = rating or 0.0
    await db.commit()
    await db.refresh(product)


async def ensure_product_available(product_id: int, db: AsyncSession) -> None:
    """Check if a product exists and is active."""
    product = await get_product_obj(product_id, db)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or inactive",
        )