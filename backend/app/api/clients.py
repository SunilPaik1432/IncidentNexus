from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.entities import Client, User
from app.schemas.incident import ClientCreate, ClientOut

router = APIRouter(prefix="/api/v1/clients", tags=["clients"])


@router.get("", response_model=list[ClientOut])
async def list_clients(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Client).order_by(Client.name.asc()))).scalars().all()
    return [ClientOut.model_validate(c) for c in rows]


@router.post("", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
async def create_client(
    payload: ClientCreate,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(select(Client).where((Client.slug == payload.slug) | (Client.name == payload.name)))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Client name or slug already exists")

    client = Client(
        name=payload.name.strip(),
        slug=payload.slug.strip().lower(),
        contact_email=payload.contact_email.strip().lower(),
        tier=payload.tier,
    )
    db.add(client)
    await db.commit()
    await db.refresh(client)
    return ClientOut.model_validate(client)
