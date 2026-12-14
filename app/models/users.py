from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String
from typing import TYPE_CHECKING

from app.models.base import BaseId, IsActiveMixin

if TYPE_CHECKING:
    from .products import Product
    from .reviews import Review
    from .cart_items import CartItem
    from .orders import Order


class User(BaseId, IsActiveMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String, nullable=False, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False, default="buyer")

    products: Mapped[list["Product"]] = relationship(
        "Product",
        back_populates="seller"
    )

    reviews: Mapped[list["Review"]] = relationship(
        "Review",
        back_populates="user"
    )

    cart_items: Mapped[list["CartItem"]] = relationship(
        "CartItem",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    orders: Mapped[list["Order"]] = relationship(
        "Order",
        back_populates="user",
        cascade="all, delete-orphan"
    )