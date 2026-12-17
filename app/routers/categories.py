from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, User
from app.routers.auth import get_current_user


router = APIRouter(prefix="/categories", tags=["Категории"])


@router.get("/")
def get_categories(db: Session = Depends(get_db)):
    categories = db.scalars(
        select(Category).order_by(Category.id)
    ).all()

    return categories


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_category(
    name: str,
    response_time_limit: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав",
        )

    if response_time_limit <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Норматив времени должен быть больше нуля",
        )

    existing = db.scalar(
        select(Category).where(Category.name == name)
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Такая категория уже существует",
        )

    category = Category(
        name=name,
        response_time_limit=response_time_limit,
    )

    db.add(category)
    db.commit()
    db.refresh(category)

    return category