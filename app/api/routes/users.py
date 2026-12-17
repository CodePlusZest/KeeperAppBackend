from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import UserRead
from app.schemas.preferences import ThemePreferenceRead, ThemePreferenceUpdate
from app.schemas.users import UserProfileUpdate

router = APIRouter(prefix="/users", tags=["users"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/me/profile", response_model=UserRead)
def get_my_profile(current_user: CurrentUser) -> UserRead:
    return UserRead.model_validate(current_user)


@router.patch("/me/profile", response_model=UserRead)
def update_my_profile(
    payload: UserProfileUpdate,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> UserRead:
    current_user.first_name = payload.first_name
    current_user.last_name = payload.last_name
    current_user.birthday = payload.birthday
    db.commit()
    db.refresh(current_user)
    return UserRead.model_validate(current_user)


@router.get("/me/preferences", response_model=ThemePreferenceRead)
def get_my_preferences(current_user: CurrentUser) -> ThemePreferenceRead:
    return ThemePreferenceRead(theme_preference=current_user.theme_preference)


@router.patch("/me/preferences", response_model=ThemePreferenceRead)
def update_my_preferences(
    payload: ThemePreferenceUpdate,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> ThemePreferenceRead:
    current_user.theme_preference = payload.theme_preference
    db.commit()
    db.refresh(current_user)
    return ThemePreferenceRead(theme_preference=current_user.theme_preference)
