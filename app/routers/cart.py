from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import get_current_user
from app.db_depends import get_async_db
from app.models.cart_items import CartItem as CartItemModel
from app.models.users import User as UserModel
from app.schemas import (
    Cart as CartSchema,
    CartItem as CartItemSchema,
    CartItemCreate,
    CartItemUpdate,
)
from app.routers.utils import ensure_product_available

router = APIRouter(
    prefix="/cart",
    tags=["cart"]
)


async def _get_cart_item(
        user_id: int,
        product_id: int,
        db: AsyncSession,
) -> CartItemModel | None:
    """Get a cart item."""
    result = await db.scalar(
        select(CartItemModel)
        .options(selectinload(CartItemModel.product))
        .where(
            CartItemModel.user_id == user_id,
            CartItemModel.product_id == product_id,
        )
    )
    return result


@router.get("/", response_model=CartSchema)
async def get_cart(
        current_user: UserModel = Depends(get_current_user),
        db: AsyncSession = Depends(get_async_db)
) -> CartSchema:
    """Get the current user's cart."""
    stmt = (select(CartItemModel)
            .options(selectinload(CartItemModel.product))
            .where(CartItemModel.user_id == current_user.id)
            .order_by(CartItemModel.id))
    result = await db.scalars(stmt)
    items = list(result.all())

    total_quantity = sum(item.quantity for item in items)
    price_items = (item.product.price * Decimal(item.quantity) for item in items)
    total_price = sum(price_items, Decimal("0.00"))
    return CartSchema(
        user_id=current_user.id,
        items=items,
        total_quantity=total_quantity,
        total_price=total_price
    )


@router.post("/items", response_model=CartItemSchema, status_code=status.HTTP_201_CREATED)
async def add_item_to_cart(
        payload: CartItemCreate,
        current_user: UserModel = Depends(get_current_user),
        db: AsyncSession = Depends(get_async_db)
) -> CartItemModel:
    """Add an item to the cart."""
    await ensure_product_available(payload.product_id, db)

    cart_item = await _get_cart_item(current_user.id, payload.product_id, db)
    if cart_item:
        cart_item.quantity += 1
    else:
        cart_item = CartItemModel(
            user_id=current_user.id,
            product_id=payload.product_id,
            quantity=payload.quantity
        )
        db.add(cart_item)

    await db.commit()
    updated_item = await _get_cart_item(current_user.id, payload.product_id, db)
    return updated_item


@router.put("/items/{product_id}", response_model=CartItemSchema)
async def update_cart_item(
        product_id: int,
        payload: CartItemUpdate,
        current_user: UserModel = Depends(get_current_user),
        db: AsyncSession = Depends(get_async_db)
) -> CartItemModel:
    """Update a cart item's quantity."""
    await ensure_product_available(product_id, db)

    cart_item = await _get_cart_item(current_user.id, product_id, db)
    if cart_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    cart_item.quantity = payload.quantity
    await db.commit()
    cart_item_updated = await _get_cart_item(current_user.id, product_id, db)
    return cart_item_updated


@router.delete("/items/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_item_from_cart(
        product_id: int,
        current_user: UserModel = Depends(get_current_user),
        db: AsyncSession = Depends(get_async_db)
) -> Response:
    """Remove an item from the cart."""
    cart_item = await _get_cart_item(current_user.id, product_id, db)
    if cart_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    await db.delete(cart_item)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
async def clear_cart(
        current_user: UserModel = Depends(get_current_user),
        db: AsyncSession = Depends(get_async_db)
) -> Response:
    """Remove all items from the cart."""
    await db.execute(delete(CartItemModel).where(CartItemModel.user_id == current_user.id))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
