import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Configure isolated test environment BEFORE importing app modules
_TEST_DIR = Path(tempfile.mkdtemp(prefix="incidentnexus_test_"))
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{(_TEST_DIR / 'test.db').as_posix()}"
os.environ["DATABASE_SYNC_URL"] = f"sqlite:///{(_TEST_DIR / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(_TEST_DIR / "uploads")
os.environ["ENABLE_WORKERS"] = "false"
os.environ["AUTO_SEED_DEMO"] = "false"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-at-least-32-chars"
os.environ["WEBHOOK_SECRET"] = "test-webhook-secret"

from app.core.config import get_settings
from app.core.database import Base, get_engine, get_session_factory, reset_db_engine
from app.main import create_app
from app.seed import seed_demo_data

get_settings.cache_clear()
reset_db_engine()


@pytest_asyncio.fixture(scope="function")
async def app_instance():
    reset_db_engine()
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    factory = get_session_factory()
    async with factory() as db:
        await seed_demo_data(db)

    app = create_app()
    yield app

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client(app_instance):
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def get_token(client: AsyncClient, email: str, password: str) -> str:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]
