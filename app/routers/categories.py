from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models.categories import Category as CategoryModel
from app.schemas import Category as CategorySchema, CategoryCreate
from app.db_depends import get_async_db
from app.models.users import User as UserModel
from app.auth import RoleChecker

router = APIRouter(
    prefix="/categories",
    tags=["categories"],
)


@router.get("/", response_model=list[CategorySchema])
async def get_all_categories(db: AsyncSession = Depends(get_async_db)) -> list[CategoryModel]:
    """Returns all active categories."""
    stmt = select(CategoryModel).where(CategoryModel.is_active == True)
    result = await db.scalars(stmt)
    categories = result.all()
    return list(categories)


@router.post("/", response_model=CategorySchema, status_code=status.HTTP_201_CREATED)
async def create_category(
        category: CategoryCreate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(RoleChecker(["admin"]))
) -> CategoryModel:
    """Creates a new category."""
    if category.parent_id is not None:
        stmt = select(CategoryModel).where(CategoryModel.id == category.parent_id,
                                           CategoryModel.is_active == True)
        result = await db.scalars(stmt)
        parent = result.one_or_none()
        if parent is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Parent category not found")

    db_category = CategoryModel(**category.model_dump())
    db.add(db_category)
    await db.commit()
    return db_category


@router.put("/{category_id}", response_model=CategorySchema)
async def update_category(
        category_id: int, category: CategoryCreate,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(RoleChecker(["admin"]))
) -> CategoryModel:
    """Updates a category by ID."""
    stmt = select(CategoryModel).where(CategoryModel.id == category_id,
                                       CategoryModel.is_active == True)
    result = await db.scalars(stmt)
    db_category: CategoryModel | None = result.one_or_none()
    if db_category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    if category.parent_id is not None:
        stmt_parent = select(CategoryModel).where(CategoryModel.id == category.parent_id,
                                                  CategoryModel.is_active == True)
        result_parent = await db.scalars(stmt_parent)
        parent: CategoryModel | None = result_parent.one_or_none()
        if parent is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Parent category not found")
        if parent.id == category_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category cannot be its own parent")

    update_data = category.model_dump(exclude_unset=True)
    stmt_update = update(CategoryModel).where(CategoryModel.id == category_id).values(
        **update_data
    )
    await db.execute(stmt_update)
    await db.commit()
    return db_category


@router.delete("/{category_id}", response_model=CategorySchema, status_code=status.HTTP_200_OK)
async def delete_category(
        category_id: int,
        db: AsyncSession = Depends(get_async_db),
        current_user: UserModel = Depends(RoleChecker(["admin"]))
) -> CategoryModel:
    """Soft-deletes a category by ID."""
    stmt = select(CategoryModel).where(CategoryModel.id == category_id)
    result = await db.scalars(stmt)
    category: CategoryModel | None = result.one_or_none()
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    stmt_upd = update(CategoryModel).where(CategoryModel.id == category_id).values(is_active=False)
    await db.execute(stmt_upd)
    await db.commit()
    return category
