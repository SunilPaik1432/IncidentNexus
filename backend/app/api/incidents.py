from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.entities import Incident, User
from app.schemas.incident import (
    AttachmentOut,
    IncidentCreate,
    IncidentDetailOut,
    IncidentOut,
    IncidentUpdate,
    NoteCreate,
    TimelineEventOut,
)
from app.services.attachment_service import get_attachment_file, save_attachment
from app.services.incident_service import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    add_note,
    create_incident_manual,
    get_incident_by_id,
    update_incident,
)

router = APIRouter(prefix="/api/v1/incidents", tags=["incidents"])


@router.get("", response_model=list[IncidentOut])
async def list_incidents(
    client_id: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    owner_id: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Incident).order_by(Incident.created_at.desc())
    if client_id:
        stmt = stmt.where(Incident.client_id == client_id)
    if severity:
        stmt = stmt.where(Incident.severity == severity)
    if status_filter:
        stmt = stmt.where(Incident.status == status_filter)
    if owner_id:
        stmt = stmt.where(Incident.owner_id == owner_id)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Incident.title.ilike(pattern),
                Incident.incident_key.ilike(pattern),
                Incident.description.ilike(pattern),
            )
        )
    rows = (await db.execute(stmt)).scalars().all()
    return [IncidentOut.model_validate(i) for i in rows]


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
async def create_incident(
    payload: IncidentCreate,
    current_user: User = Depends(require_roles("admin", "analyst")),
    db: AsyncSession = Depends(get_db),
):
    try:
        inc = await create_incident_manual(db, payload, actor=current_user)
        return IncidentOut.model_validate(inc)
    except BadRequestError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/{incident_id}", response_model=IncidentDetailOut)
async def get_incident(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        inc = await get_incident_by_id(db, incident_id, with_details=True)
        return IncidentDetailOut.model_validate(inc)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.patch("/{incident_id}", response_model=IncidentDetailOut)
async def patch_incident(
    incident_id: str,
    payload: IncidentUpdate,
    current_user: User = Depends(require_roles("admin", "analyst")),
    db: AsyncSession = Depends(get_db),
):
    try:
        inc = await update_incident(db, incident_id, payload, actor=current_user)
        return IncidentDetailOut.model_validate(inc)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except BadRequestError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("/{incident_id}/notes", response_model=TimelineEventOut, status_code=status.HTTP_201_CREATED)
async def create_note(
    incident_id: str,
    payload: NoteCreate,
    current_user: User = Depends(require_roles("admin", "analyst")),
    db: AsyncSession = Depends(get_db),
):
    try:
        event = await add_note(db, incident_id, payload.message, actor=current_user)
        return TimelineEventOut.model_validate(event)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("/{incident_id}/attachments", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED)
async def upload_attachment(
    incident_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("admin", "analyst")),
    db: AsyncSession = Depends(get_db),
):
    try:
        att = await save_attachment(db, incident_id, file, actor=current_user)
        return AttachmentOut.model_validate(att)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except BadRequestError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/{incident_id}/attachments/{attachment_id}/download")
async def download_attachment(
    incident_id: str,
    attachment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        att, file_path = await get_attachment_file(db, incident_id, attachment_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return FileResponse(
        path=str(file_path),
        media_type="application/octet-stream",
        filename=att.original_filename,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="{att.original_filename}"',
        },
    )
