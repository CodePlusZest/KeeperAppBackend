from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.note import Note
from app.models.user import User
from app.schemas.note import (
    ArchiveUpdate,
    NoteCreate,
    NoteRead,
    NoteReplace,
    NoteStatus,
    NoteUpdate,
    PinUpdate,
)

router = APIRouter(prefix="/notes", tags=["notes"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def get_note_or_404(note_id: UUID, user: User, db: Session) -> Note:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )
    if note.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )
    return note


@router.get("", response_model=list[NoteRead])
def list_notes(
    db: DatabaseSession,
    current_user: CurrentUser,
    note_status: Annotated[NoteStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Note]:
    statement = select(Note).where(Note.user_id == current_user.id)
    if note_status is not None:
        statement = statement.where(Note.status == note_status.value)
    if q:
        search = f"%{q.strip()}%"
        statement = statement.where(
            or_(Note.title.ilike(search), Note.content.ilike(search))
        )

    statement = (
        statement.order_by(Note.pinned.desc(), Note.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(statement))


@router.post("", response_model=NoteRead, status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteCreate, db: DatabaseSession, current_user: CurrentUser) -> Note:
    note = Note(user_id=current_user.id, **payload.model_dump())
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.get("/search", response_model=list[NoteRead])
def search_notes(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    db: DatabaseSession,
    current_user: CurrentUser,
    note_status: Annotated[NoteStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Note]:
    search = f"%{q.strip()}%"
    statement = (
        select(Note)
        .where(Note.user_id == current_user.id)
        .where(or_(Note.title.ilike(search), Note.content.ilike(search)))
    )
    if note_status is not None:
        statement = statement.where(Note.status == note_status.value)
    statement = (
        statement.order_by(Note.pinned.desc(), Note.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(statement))


@router.patch("/{note_id}/pin", response_model=NoteRead)
def set_note_pinned(
    note_id: UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
    payload: PinUpdate | None = None,
) -> Note:
    note = get_note_or_404(note_id, current_user, db)
    note.pinned = not note.pinned if payload is None else payload.pinned
    db.commit()
    db.refresh(note)
    return note


@router.patch("/{note_id}/archive", response_model=NoteRead)
def set_note_archived(
    note_id: UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
    payload: ArchiveUpdate | None = None,
) -> Note:
    note = get_note_or_404(note_id, current_user, db)
    if payload is None:
        note.status = (
            "active"
            if note.status == "archived"
            else "archived"
        )
    else:
        note.status = "archived" if payload.archived else "active"
    db.commit()
    db.refresh(note)
    return note


@router.get("/{note_id}", response_model=NoteRead)
def read_note(note_id: UUID, db: DatabaseSession, current_user: CurrentUser) -> Note:
    return get_note_or_404(note_id, current_user, db)


@router.put("/{note_id}", response_model=NoteRead)
def replace_note(
    note_id: UUID,
    payload: NoteReplace,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> Note:
    note = get_note_or_404(note_id, current_user, db)
    note.title = payload.title
    note.content = payload.content
    db.commit()
    db.refresh(note)
    return note


@router.patch("/{note_id}", response_model=NoteRead)
def update_note(
    note_id: UUID,
    payload: NoteUpdate,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> Note:
    note = get_note_or_404(note_id, current_user, db)
    for field, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(note, field, value.value if isinstance(value, NoteStatus) else value)

    if not note.title.strip() and not note.content.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A note must have a title or content",
        )

    db.commit()
    db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> Response:
    note = get_note_or_404(note_id, current_user, db)
    db.delete(note)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)