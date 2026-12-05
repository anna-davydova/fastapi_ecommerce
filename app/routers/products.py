from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models.products import Product as ProductModel
from app.models.categories import Category as CategoryModel
from app.schemas import Product as ProductSchema, ProductCreate
from app.db_depends import get_async_db
from app.models.users import User as UserModel
from app.auth import RoleChecker
from app.routers.utils import get_product_obj, get_category_obj

router = APIRouter(
    prefix="/products",
    tags=["products"]
)


@router.get("/", response_model=list[ProductSchema])
async def get_all_products(db: AsyncSession = Depends(get_async_db)) -> list[ProductModel]:
    """Return all active products."""
    stmt = select(ProductModel).join(CategoryModel).where(
        ProductModel.is_active == True,
        CategoryModel.is_active == True,
        ProductModel.stock > 0
    )
    result = await db.scalars(stmt)
    return list(result.all())


@router.post("/", response_model=ProductSchema, status_code=status.HTTP_201_CREATED)
async def create_product(
        product: ProductCreate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(RoleChecker(["seller"]))
) -> ProductModel:
    """Create a new product associated with the current seller ('seller' role only)."""
    db_category = await get_category_obj(value=product.category_id, db=db)
    if db_category is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category not found or inactive")

    db_product = ProductModel(**product.model_dump(), seller_id=current_user.id)
    db.add(db_product)
    await db.commit()
    await db.refresh(db_product)
    return db_product


@router.get("/category/{category_id}", response_model=list[ProductSchema])
async def get_products_by_category(category_id: int, db: AsyncSession = Depends(get_async_db)) -> list[ProductModel]:
    """Return all products by category."""
    db_category = await get_category_obj(value=category_id, db=db)
    if db_category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found or inactive")

    stmt_db_products = select(ProductModel).where(ProductModel.category_id == category_id,
                                                  ProductModel.is_active == True)
    result_products = await db.scalars(stmt_db_products)
    return list(result_products.all())


@router.get("/{product_id}", response_model=ProductSchema)
async def get_product(product_id: int, db: AsyncSession = Depends(get_async_db)) -> ProductModel:
    """Return a product by ID."""
    db_product = await get_product_obj(value=product_id, db=db)
    if db_product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found or inactive")

    category = await get_category_obj(value=db_product.category_id, db=db)
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found or inactive")

    return db_product


@router.put("/{product_id}", response_model=ProductSchema)
async def update_product(
        product_id: int,
        product: ProductCreate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(RoleChecker(["seller", "admin"]))
) -> ProductModel:
    """Update a product owned by the current seller ('seller' and 'admin' roles only)."""
    db_product = await get_product_obj(value=product_id, db=db)
    if db_product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found or inactive")
    if db_product.seller_id != current_user.id and current_user.role == "seller":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only update your own products")

    db_category = await get_category_obj(value=product.category_id, db=db)
    if db_category is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category not found or inactive")

    stmt_update = update(ProductModel).where(ProductModel.id == product_id).values(
        **product.model_dump(exclude_unset=True))
    await db.execute(stmt_update)
    await db.commit()
    await db.refresh(db_product)
    return db_product


@router.delete("/{product_id}", response_model=ProductSchema)
async def delete_product(
        product_id: int,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(RoleChecker(["seller", "admin"]))
) -> ProductModel:
    """Soft-delete a product by ID owned by the current seller ('seller' and 'admin' roles only)."""
    db_product = await get_product_obj(value=product_id, db=db)
    if db_product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found or inactive")
    if db_product.seller_id != current_user.id and current_user.role == "seller":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own products")

    db_product.is_active = False
    await db.commit()
    await db.refresh(db_product)
    return db_product
