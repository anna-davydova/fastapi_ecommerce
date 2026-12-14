from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from decimal import Decimal

from app.auth import get_current_user
from app.db_depends import get_async_db
from app.models.cart_items import CartItem as CartItemModel
from app.models.orders import Order as OrderModel, OrderItem as OrderItemModel
from app.models.users import User as UserModel
from app.schemas import Order as OrderSchema, OrderList

router = APIRouter(
    prefix="/orders",
    tags=["orders"]
)


async def _load_order_with_items(order_id: int, db: AsyncSession) -> OrderModel | None:
    """Get an order with its items."""
    result = await db.scalar(
        select(OrderModel)
        .options(
            selectinload(OrderModel.items).selectinload(OrderItemModel.product),
        )
        .where(OrderModel.id == order_id)
    )
    return result


@router.post("/checkout", response_model=OrderSchema, status_code=status.HTTP_201_CREATED)
async def checkout_order(
        current_user: UserModel = Depends(get_current_user),
        db: AsyncSession = Depends(get_async_db)
) -> OrderModel:
    """Create an order based on the user's current cart.

    Save order items, deduct stock quantities, and clear the cart.
    """
    stmt_cart = ((select(CartItemModel)
                  .options(selectinload(CartItemModel.product))
                  .where(CartItemModel.user_id == current_user.id))
                 .order_by(CartItemModel.id))
    cart_result = await db.scalars(stmt_cart)
    cart_items = cart_result.all()
    if not cart_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")

    order = OrderModel(user_id=current_user.id)
    total_amount = Decimal("0")

    for cart_item in cart_items:
        product = cart_item.product
        if not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product {cart_item.product_id} is unavailable"
            )
        if product.stock < cart_item.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Not enough stock for product {product.name}"
            )

        unit_price = product.price
        total_price = unit_price * cart_item.quantity
        total_amount += total_price

        order_item = OrderItemModel(
            product_id=cart_item.product_id,
            quantity=cart_item.quantity,
            unit_price=unit_price,
            total_price=total_price

        )
        order.items.append(order_item)
        product.stock -= cart_item.quantity
    order.total_amount = total_amount
    db.add(order)

    await db.execute(delete(CartItemModel).where(CartItemModel.user_id == current_user.id))
    await db.commit()

    created_order = await _load_order_with_items(order.id, db)
    if not created_order:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to load created order")
    return created_order


@router.get("/", response_model=OrderList)
async def list_orders(
        page: int = Query(1, ge=1),
        page_size: int = Query(10, ge=1, le=100),
        current_user: UserModel = Depends(get_current_user),
        db: AsyncSession = Depends(get_async_db)
) -> OrderList:
    """Return the current user's orders with pagination."""
    stmt = select(func.count(OrderModel.id)).where(OrderModel.user_id == current_user.id)
    total = await db.scalar(stmt)
    result_stmt = (
        select(OrderModel)
        .options(selectinload(OrderModel.items).selectinload((OrderItemModel.product)))
        .where(OrderModel.user_id == current_user.id)
        .order_by(OrderModel.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.scalars(result_stmt)
    orders = list(result.all())
    return OrderList(
        items=orders,
        total=total or 0,
        page=page,
        page_size=page_size
    )


@router.get("/{order_id}", response_model=OrderSchema)
async def get_order(
        order_id: int,
        current_user: UserModel = Depends(get_current_user),
        db: AsyncSession = Depends(get_async_db)
) -> OrderModel:
    """Return the user's order details."""
    order = await _load_order_with_items(order_id, db)
    if order is None or order.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order
