from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Integer, String, Numeric, ForeignKey, Float, text, Computed, Index
from sqlalchemy.dialects.postgresql import TSVECTOR
from decimal import Decimal
from typing import TYPE_CHECKING

from app.models.base import BaseId, IsActiveMixin, TimestampMixin

if TYPE_CHECKING:
    from .categories import Category
    from .users import User
    from .reviews import Review
    from .cart_items import CartItem
    from .orders import OrderItem

class Product(BaseId, IsActiveMixin, TimestampMixin):
    __tablename__ = "products"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(200), nullable=True)
    stock: Mapped[int] = mapped_column(Integer, nullable=False)
    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("categories.id"), nullable=False)
    seller_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default=text('0'))

    tsv: Mapped[TSVECTOR] = mapped_column(
        TSVECTOR,
        Computed(
            """
            setweight(to_tsvector('english', coalesce(name, '')), 'A')
            || 
            setweight(to_tsvector('english', coalesce(description, '')), 'B')
            """,
            persisted=True,
        ),
        nullable=False,
    )

    category: Mapped["Category"] = relationship(
        "Category",
        back_populates="products"
    )
    seller: Mapped["User"] = relationship(
        "User",
        back_populates="products"
    )
    reviews: Mapped[list["Review"]] = relationship(
        "Review",
        back_populates="product"
    )

    cart_items: Mapped[list["CartItem"]] = relationship(
        "CartItem",
        back_populates="product",
        cascade="all, delete-orphan"
    )

    order_items: Mapped[list["OrderItem"]] = relationship(
        "OrderItem",
        back_populates="product"
    )


    __table_args__ = (
        Index("ix_products_tsv_gin", "tsv", postgresql_using="gin"),
    )