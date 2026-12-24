import hashlib
import os
import re
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.entities import Attachment, Incident, TimelineEvent, User
from app.services.incident_service import BadRequestError, NotFoundError
from app.services.ws_manager import ws_manager

ALLOWED_EXTENSIONS = {".txt", ".log", ".json", ".csv", ".png", ".jpg", ".jpeg", ".pdf", ".md"}
ALLOWED_CONTENT_TYPES = {
    "text/plain",
    "text/csv",
    "text/markdown",
    "application/json",
    "application/pdf",
    "image/png",
    "image/jpeg",
    "application/octet-stream",  # fallback when browser/curl sends generic type with valid extension
}

_FILENAME_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = _FILENAME_SAFE_RE.sub("_", base).strip("._")
    return cleaned[:120] or "attachment.bin"


async def save_attachment(
    db: AsyncSession,
    incident_id: str,
    file: UploadFile,
    actor: User,
) -> Attachment:
    settings = get_settings()
    incident = (await db.execute(select(Incident).where(Incident.id == incident_id))).scalar_one_or_none()
    if not incident:
        raise NotFoundError("Incident not found")

    original_name = sanitize_filename(file.filename or "file.txt")
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BadRequestError(f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}")

    content_type = (file.content_type or "application/octet-stream").split(";")[0].strip().lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise BadRequestError(f"Unsupported content type '{content_type}'")

    content = await file.read()
    if len(content) == 0:
        raise BadRequestError("Empty files are not allowed")
    if len(content) > settings.MAX_ATTACHMENT_BYTES:
        raise BadRequestError(f"File exceeds maximum size of {settings.MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB")

    upload_root = Path(settings.UPLOAD_DIR).resolve()
    upload_root.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    target_path = (upload_root / stored_name).resolve()
    if upload_root not in target_path.parents:
        raise BadRequestError("Invalid storage path")

    sha256_hex = hashlib.sha256(content).hexdigest()
    target_path.write_bytes(content)

    attachment = Attachment(
        incident_id=incident.id,
        uploaded_by_id=actor.id,
        uploaded_by_name=actor.full_name,
        original_filename=original_name,
        stored_filename=stored_name,
        content_type=content_type,
        size_bytes=len(content),
        sha256_hash=sha256_hex,
    )
    db.add(attachment)
    db.add(
        TimelineEvent(
            incident_id=incident.id,
            actor_id=actor.id,
            actor_name=actor.full_name,
            event_type="attachment_added",
            message=f"Uploaded attachment '{original_name}' ({len(content)} bytes).",
            metadata_json={"filename": original_name, "size_bytes": len(content), "sha256": sha256_hex},
        )
    )
    await db.commit()
    await db.refresh(attachment)
    await ws_manager.broadcast_all(
        {"type": "incident.updated", "incident_id": incident.id, "reason": "attachment_added"}
    )
    return attachment


async def get_attachment_file(
    db: AsyncSession,
    incident_id: str,
    attachment_id: str,
) -> tuple[Attachment, Path]:
    settings = get_settings()
    stmt = select(Attachment).where(
        Attachment.id == attachment_id,
        Attachment.incident_id == incident_id,
    )
    att = (await db.execute(stmt)).scalar_one_or_none()
    if not att:
        raise NotFoundError("Attachment not found")

    upload_root = Path(settings.UPLOAD_DIR).resolve()
    file_path = (upload_root / os.path.basename(att.stored_filename)).resolve()
    if upload_root not in file_path.parents or not file_path.exists():
        raise NotFoundError("Attachment file missing on storage")

    return att, file_path
