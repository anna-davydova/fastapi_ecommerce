from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Integer, Boolean

from app.database import Base


class BaseId(Base):
    __abstract__ = True

    id: Mapped[int] = mapped_column(Integer, primary_key=True)


class IsActiveMixin:
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)