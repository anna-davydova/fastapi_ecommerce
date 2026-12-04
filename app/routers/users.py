from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi.security import OAuth2PasswordRequestForm
import jwt

from app.schemas import UserCreate, User as UserSchema, RefreshTokenRequest
from app.db_depends import get_async_db
from app.models.users import User as UserModel
from app.auth import hash_password, verify_password, create_access_token, create_refresh_token
from app.config import ALGORITHM, SECRET_KEY

router = APIRouter(
    prefix="/users",
    tags=["users"]
)


@router.post("/", response_model=UserSchema, status_code=status.HTTP_201_CREATED)
async def create_user(user: UserCreate, db: AsyncSession = Depends(get_async_db)) -> UserModel:
    """Creates a new user with the role of 'buyer' or 'seller'."""
    stmt_email = select(UserModel).where(UserModel.email == user.email)
    email: UserModel | None = await db.scalar(stmt_email)
    if email:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    new_user = UserModel(
        email=user.email,
        hashed_password=hash_password(user.password.get_secret_value()),
        role=user.role
    )
    db.add(new_user)
    await db.commit()
    return new_user


@router.post("/token")
async def login_user(
        form_data: OAuth2PasswordRequestForm = Depends(),
        db: AsyncSession = Depends(get_async_db)
) -> dict[str, str]:
    """Authenticates a user and returns access and refresh tokens."""
    stmt = select(UserModel).where(UserModel.email == form_data.username,
                                   UserModel.is_active == True)
    user = await db.scalar(stmt)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )
    access_token = create_access_token(data={"sub": user.email, "role": user.role, "id": user.id})
    refresh_token = create_refresh_token(data={"sub": user.email, "role": user.role, "id": user.id})
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"}


@router.post("/refresh-token")
async def refresh_token(body: RefreshTokenRequest, db: AsyncSession = Depends(get_async_db)) -> dict[str, str]:
    """Issues a new refresh token using the old refresh token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    old_refresh_token = body.refresh_token

    try:
        payload = jwt.decode(old_refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str | None = payload.get("sub")
        token_type: str | None = payload.get("token_type")

        if email is None or token_type != "refresh":
            raise credentials_exception

    except jwt.ExpiredSignatureError:
        raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    stmt = select(UserModel).where(
            UserModel.email == email,
            UserModel.is_active == True
        )
    user = await db.scalar(stmt)
    if user is None:
        raise credentials_exception

    new_refresh_token = create_refresh_token(
        data={"sub": user.email, "role": user.role, "id": user.id}
    )

    return {
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
    }

@router.post("/access-token")
async def access_token(body: RefreshTokenRequest, db: AsyncSession = Depends(get_async_db)) -> dict[str, str]:
    """Issues a new access token using the current refresh token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(body.refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str | None = payload.get("sub")
        token_type: str | None = payload.get("token_type")

        if email is None or token_type != "refresh":
            raise credentials_exception

    except jwt.ExpiredSignatureError:
        raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    stmt = select(UserModel).where(
        UserModel.email == email,
        UserModel.is_active == True
    )
    user = await db.scalar(stmt)
    if user is None:
        raise credentials_exception

    new_access_token = create_access_token(data={"sub": user.email, "role": user.role, "id": user.id})

    return {
        "access_token": new_access_token,
        "token_type": "bearer",
    }