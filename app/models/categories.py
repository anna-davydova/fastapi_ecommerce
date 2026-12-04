from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Integer, String, ForeignKey
from typing import TYPE_CHECKING

from app.models.base import BaseId, IsActiveMixin

if TYPE_CHECKING:
    from .products import Product


class Category(BaseId, IsActiveMixin):
    __tablename__ = "categories"

    name: Mapped[str] = mapped_column(String(50), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("categories.id"), nullable=True)

    products: Mapped[list["Product"]] = relationship(
        "Product",
        back_populates="category"
    )

    parent: Mapped["Category | None"] = relationship(
        "Category",
        back_populates="children",
        remote_side="Category.id"
    )

    children: Mapped[list["Category"]] = relationship(
        "Category",
        back_populates="parent"
    )
