from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, desc

from app.models.products import Product as ProductModel
from app.models.categories import Category as CategoryModel
from app.schemas import Product as ProductSchema, ProductCreate, ProductList
from app.db_depends import get_async_db
from app.models.users import User as UserModel
from app.auth import RoleChecker
from app.routers.utils import get_product_obj, get_category_obj

router = APIRouter(
    prefix="/products",
    tags=["products"]
)


@router.get("/", response_model=ProductList)
async def get_all_products(
        page: int = Query(1, ge=1),
        page_size: int = Query(20, ge=1, le=100),
        category_id: int | None = Query(None),
        search: str | None = Query(None, min_length=1, description="Product name search"),
        min_price: float | None = Query(None, ge=0),
        max_price: float | None = Query(None, ge=0),
        in_stock: bool | None = Query(None),
        seller_id: int | None = Query(None),
        created_at_sort: bool | None = Query(None),
        db: AsyncSession = Depends(get_async_db)
) -> ProductList:
    """Return all active products."""
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_price must not be greater than max_price",
        )

    filters = [ProductModel.is_active == True]
    if category_id is not None:
        filters.append(ProductModel.category_id == category_id)
    if min_price is not None:
        filters.append(ProductModel.price >= min_price)
    if max_price is not None:
        filters.append(ProductModel.price <= max_price)
    if in_stock is not None:
        filters.append(ProductModel.stock > 0 if in_stock else ProductModel.stock == 0)
    if seller_id is not None:
        filters.append(ProductModel.seller_id == seller_id)

    sort = ProductModel.created_at if created_at_sort else ProductModel.id

    rank_col = None
    if search:
        search_value = search.strip()
        if search_value:
            ts_query = func.websearch_to_tsquery('english', search_value)
            filters.append(ProductModel.tsv.op('@@')(ts_query))
            rank_col = func.ts_rank_cd(ProductModel.tsv, ts_query).label("rank")

    total_stmt = select(func.count()).select_from(ProductModel).where(*filters)
    total = await db.scalar(total_stmt) or 0

    if rank_col is not None:
        products_stmt = (
            select(ProductModel, rank_col)
            .where(*filters)
            .order_by(desc(rank_col), ProductModel.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await db.execute(products_stmt)
        rows = result.all()
        items = [row[0] for row in rows]
    else:
        products_stmt = (
            select(ProductModel)
            .where(*filters)
            .order_by(ProductModel.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = (await db.scalars(products_stmt)).all()
    return ProductList(
        items=list(items),
        total=total,
        page=page,
        page_size=page_size,
    )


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
