from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.schemas import Review as ReviewSchema, ReviewCreate
from app.models.reviews import Review as ReviewModel
from app.models.products import Product as ProductModel
from app.models.users import User as UserModel
from app.db_depends import get_async_db
from app.auth import RoleChecker

router = APIRouter(
    prefix="/reviews",
    tags=["reviews"]
)


async def update_product_rating(product_id: int, db: AsyncSession) -> None:
    """Updates product rating after adding a new review"""
    product = await db.get(ProductModel, product_id)
    stmt_rating = select(func.avg(ReviewModel.grade)).where(ReviewModel.product_id == product_id,
                                                            ReviewModel.is_active == True)
    rating = await db.scalar(stmt_rating)
    product.rating = rating or 0.0
    await db.commit()
    await db.refresh(product)


@router.get("/", response_model=list[ReviewSchema])
async def get_all_reviews(db: AsyncSession = Depends(get_async_db)) -> list[ReviewModel]:
    """Returns all active reviews."""
    stmt = select(ReviewModel).join(ProductModel).where(ReviewModel.is_active == True,
                                                        ProductModel.is_active == True)
    reviews = await db.scalars(stmt)
    return list(reviews.all())


@router.get("/products/{product_id}/reviews", response_model=list[ReviewSchema])
async def get_product_reviews(product_id: int, db: AsyncSession = Depends(get_async_db)) -> list[ReviewModel]:
    """Returns all reviews of the product."""
    stmt_product = select(ProductModel).where(ProductModel.id == product_id,
                                              ProductModel.is_active == True)
    product = await db.scalar(stmt_product)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found or inactive")
    stmt_reviews = select(ReviewModel).where(ReviewModel.product_id == product_id,
                                             ReviewModel.is_active == True)
    reviews = await db.scalars(stmt_reviews)
    return list(reviews.all())


@router.post("/reviews", response_model=ReviewSchema, status_code=status.HTTP_201_CREATED)
async def create_review(
        review: ReviewCreate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(RoleChecker(["buyer"]))
) -> ReviewModel:
    """Creates a new review of the product associated with the current buyer ('buyer' role only)."""
    stmt_product = select(ProductModel).where(ProductModel.id == review.product_id,
                                              ProductModel.is_active == True)
    product = await db.scalar(stmt_product)
    if product is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product not found or inactive")
    new_review = ReviewModel(**review.model_dump(), user_id=current_user.id)
    db.add(new_review)
    await db.commit()
    await update_product_rating(review.product_id, db)
    return new_review


@router.delete("/reviews/{review_id}")
async def delete_review(
        review_id: int,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(RoleChecker(["admin"]))
) -> dict[str, str]:
    stmt_review = select(ReviewModel).where(ReviewModel.id == review_id,
                                            ReviewModel.is_active == True)
    review = await db.scalar(stmt_review)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found or inactive")
    review.is_active = False
    await db.commit()
    await update_product_rating(review.product_id, db)
    return {"message": "Review deleted"}
