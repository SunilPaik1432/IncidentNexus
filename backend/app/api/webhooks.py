import hashlib
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.logging import get_logger
from app.core.rate_limit import enforce_rate_limit
from app.core.security import verify_webhook_signature
from app.schemas.incident import IncidentOut, WebhookIncidentCreate, WebhookResponse
from app.services.incident_service import BadRequestError, create_incident_from_webhook

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])
logger = get_logger(__name__)


@router.post("/incidents", response_model=WebhookResponse, status_code=status.HTTP_201_CREATED)
async def ingest_incident_webhook(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    x_webhook_signature: str | None = Header(default=None, alias="X-Webhook-Signature"),
    x_webhook_timestamp: str | None = Header(default=None, alias="X-Webhook-Timestamp"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    settings = get_settings()
    enforce_rate_limit(request, "webhook", settings.RATE_LIMIT_WEBHOOK_PER_MIN)
    raw_body = await request.body()
    if len(raw_body) > settings.MAX_WEBHOOK_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Webhook payload exceeds {settings.MAX_WEBHOOK_BYTES} bytes",
        )
    valid, reason = verify_webhook_signature(x_webhook_signature, x_webhook_timestamp, raw_body)
    if not valid:
        logger.warning("webhook_rejected", reason=reason, client_ip=request.client.host if request.client else None)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=reason)

    try:
        payload = WebhookIncidentCreate.model_validate_json(raw_body)
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.errors())

    resolved_key = (idempotency_key or payload.external_id or "").strip()
    if not resolved_key:
        resolved_key = hashlib.sha256(raw_body).hexdigest()

    try:
        incident, is_replay = await create_incident_from_webhook(
            db,
            payload=payload,
            idempotency_key=resolved_key,
            raw_body=raw_body,
            source_ip=request.client.host if request.client else None,
        )
    except BadRequestError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if is_replay:
        response.status_code = status.HTTP_200_OK
        return WebhookResponse(status="idempotent_replay", incident=IncidentOut.model_validate(incident))

    return WebhookResponse(status="created", incident=IncidentOut.model_validate(incident))
