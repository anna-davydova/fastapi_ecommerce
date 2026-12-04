from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import ForeignKey, Integer, Text, DateTime, func, CheckConstraint
from datetime import datetime
from typing import TYPE_CHECKING

from app.models.base import BaseId, IsActiveMixin

if TYPE_CHECKING:
    from .products import Product
    from .users import User


class Review(BaseId, IsActiveMixin):
    __tablename__ = "reviews"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    comment_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    grade: Mapped[int] = mapped_column(Integer, nullable=False)

    user: Mapped["User"] = relationship(
        "User",
        back_populates="reviews"
    )

    product: Mapped["Product"] = relationship(
        "Product",
        back_populates="reviews"
    )

    __table_args__ = (
        CheckConstraint("grade BETWEEN 1 AND 5"),
    )
