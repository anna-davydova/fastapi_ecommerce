from pydantic import BaseModel, Field, ConfigDict, EmailStr, SecretStr
from decimal import Decimal
from typing import Annotated
from datetime import datetime
from fastapi import Form


class CategoryCreate(BaseModel):
    name: Annotated[str, Field(min_length=3, max_length=50, description="Category name (3-50 characters)")]
    parent_id: Annotated[int | None, Field(default=None, description="Parent category ID (optional)")]


class Category(BaseModel):
    id: Annotated[int, Field(description="Category ID")]
    name: Annotated[str, Field(description="Category name")]
    parent_id: Annotated[int | None, Field(default=None, description="Parent category ID (optional)")]
    is_active: Annotated[bool, Field(description="Category activity status")]

    model_config = ConfigDict(from_attributes=True)


class ProductCreate(BaseModel):
    name: Annotated[str, Field(min_length=3, max_length=100, description="Product name (3-100 characters)")]
    description: Annotated[
        str | None, Field(default=None, max_length=500, description="Product description (max 500 characters)")]
    price: Annotated[Decimal, Field(gt=0, decimal_places=2, description="Product price (greater than 0)")]
    stock: Annotated[int, Field(ge=0, description="Stock quantity (greater than or equal to 0)")]
    category_id: Annotated[int, Field(description="Product category ID")]

    @classmethod
    def as_form(
            cls,
            name: Annotated[str, Form()],
            price: Annotated[Decimal, Form()],
            stock: Annotated[int, Form()],
            category_id: Annotated[int, Form()],
            description: Annotated[str | None, Form()] = None,
    ) -> "ProductCreate":
        return cls(
            name=name,
            description=description,
            price=price,
            stock=stock,
            category_id=category_id,
        )


class Product(BaseModel):
    id: Annotated[int, Field(description="Product ID")]
    name: Annotated[str, Field(description="Product name")]
    description: Annotated[str | None, Field(default=None, description="Product description")]
    price: Annotated[Decimal, Field(gt=0, decimal_places=2, description="Product price")]
    image_url: Annotated[str | None, Field(default=None, description="Product image URL")]
    stock: Annotated[int, Field(description="Stock quantity")]
    category_id: Annotated[int, Field(description="Product category ID")]
    is_active: Annotated[bool, Field(description="Product activity status")]
    rating: Annotated[float, Field(description="Product rating")]
    created_at: Annotated[datetime, Field(description="Created date")]

    model_config = ConfigDict(from_attributes=True)


class ProductList(BaseModel):
    items: Annotated[list[Product], Field(description="Products on the current page")]
    total: Annotated[int, Field(ge=0, description="Total number of products")]
    page: Annotated[int, Field(ge=1, description="Page number")]
    page_size: Annotated[int, Field(ge=1, description="Number of products per page")]


class UserCreate(BaseModel):
    email: Annotated[EmailStr, Field(description="User email")]
    password: Annotated[SecretStr, Field(min_length=8, description="Password (min 8 characters)")]
    role: Annotated[str, Field(default="buyer", pattern="^(buyer|seller)$", description="Role: 'buyer' or 'seller'")]


class User(BaseModel):
    id: Annotated[int, Field(description="User ID")]
    email: Annotated[EmailStr, Field(description="User email")]
    is_active: Annotated[bool, Field(description="User activity status")]
    role: Annotated[str, Field(description="Role: 'buyer' or 'seller'")]

    model_config = ConfigDict(from_attributes=True)


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class ReviewCreate(BaseModel):
    product_id: Annotated[int, Field(description="Product ID")]
    comment: Annotated[str, Field(description="Review comment")]
    grade: Annotated[int, Field(ge=1, le=5, description="Product grade (1 to 5)")]


class Review(BaseModel):
    id: Annotated[int, Field(description="Review ID")]
    user_id: Annotated[int, Field(description="User ID")]
    product_id: Annotated[int, Field(description="Product ID")]
    comment: Annotated[str, Field(description="Review comment")]
    comment_date: Annotated[datetime, Field(description="Review timestamp")]
    grade: Annotated[int, Field(ge=1, le=5, description="Product grade (1 to 5)")]
    is_active: Annotated[bool, Field(description="Review activity status")]


class CartItemBase(BaseModel):
    product_id: Annotated[int, Field(description="Product ID")]
    quantity: Annotated[int, Field(ge=1, description="Product quantity")]


class CartItemCreate(CartItemBase):
    pass


class CartItemUpdate(BaseModel):
    quantity: Annotated[int, Field(ge=1, description="New product quantity")]


class CartItem(BaseModel):
    id: Annotated[int, Field(description="Cart item ID")]
    quantity: Annotated[int, Field(ge=1, description="Product quantity")]
    product: Annotated[Product, Field(description="Product information")]

    model_config = ConfigDict(from_attributes=True)


class Cart(BaseModel):
    user_id: Annotated[int, Field(description="User ID")]
    items: Annotated[list[CartItem], Field(default_factory=list, description="Cart items")]
    total_quantity: Annotated[int, Field(ge=0, description="Total product quantity")]
    total_price: Annotated[Decimal, Field(ge=0, description="Total product price")]

    model_config = ConfigDict(from_attributes=True)


class OrderItem(BaseModel):
    id: Annotated[int, Field(description="Order item ID")]
    product_id: Annotated[int, Field(description="Product ID")]
    quantity: Annotated[int, Field(description="Product quantity")]
    unit_price: Annotated[Decimal, Field(ge=0, description="Unit price at the time of purchase")]
    total_price: Annotated[Decimal, Field(ge=0, description="Total price for the item")]
    product: Annotated[Product | None, Field(None, description="Product information")]

    model_config = ConfigDict(from_attributes=True)


class Order(BaseModel):
    id: Annotated[int, Field(description="Order ID")]
    user_id: Annotated[int, Field(description="User ID")]
    status: Annotated[str, Field(description="Order status")]
    total_amount: Annotated[Decimal, Field(ge=0, description="Total order price")]
    created_at: Annotated[datetime, Field(description="Created date")]
    updated_at: Annotated[datetime | None, Field(None, description="Updated date")]
    items: Annotated[list[OrderItem], Field(default_factory=list, description="List of items")]

    model_config = ConfigDict(from_attributes=True)


class OrderList(BaseModel):
    items: Annotated[list[Order], Field(default_factory=list, description="Order items on the current page")]
    total: Annotated[int, Field(ge=0, description="Total number of items")]
    page: Annotated[int, Field(ge=1, description="Page number")]
    page_size: Annotated[int, Field(ge=1, description="Number of products per page")]

    model_config = ConfigDict(from_attributes=True)
