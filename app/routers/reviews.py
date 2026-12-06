from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.schemas import Review as ReviewSchema, ReviewCreate
from app.models.reviews import Review as ReviewModel
from app.models.products import Product as ProductModel
from app.models.users import User as UserModel
from app.db_depends import get_async_db
from app.auth import RoleChecker
from app.routers.utils import get_product_obj, update_product_rating

router = APIRouter(
    prefix="/reviews",
    tags=["reviews"]
)


@router.get("/", response_model=list[ReviewSchema])
async def get_all_reviews(db: AsyncSession = Depends(get_async_db)) -> list[ReviewModel]:
    """Return all active reviews."""
    stmt = select(ReviewModel).join(ProductModel).where(ReviewModel.is_active == True,
                                                        ProductModel.is_active == True)
    reviews = await db.scalars(stmt)
    return list(reviews.all())


@router.get("/products/{product_id}/reviews", response_model=list[ReviewSchema])
async def get_product_reviews(product_id: int, db: AsyncSession = Depends(get_async_db)) -> list[ReviewModel]:
    """Return all reviews of the product."""
    product = await get_product_obj(value=product_id, db=db)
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
    """Create a new review of the product associated with the current buyer ('buyer' role only)."""
    product = await get_product_obj(value=review.product_id, db=db)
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
        current_user: UserModel = Depends(RoleChecker(["admin", "buyer"]))
) -> dict[str, str]:
    """Soft-delete a review by ID ('admin' role only)."""
    stmt_review = select(ReviewModel).where(ReviewModel.id == review_id,
                                            ReviewModel.is_active == True)
    review = await db.scalar(stmt_review)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found or inactive")
    if current_user.role == "buyer" and review.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own reviews")
    review.is_active = False
    await db.commit()
    await update_product_rating(review.product_id, db)
    return {"message": "Review deleted"}
