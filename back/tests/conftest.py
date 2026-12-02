"""Pytest test configuration and fixtures placeholder."""
import pytest
from fastapi.testclient import TestClient

from app.api.chat import get_idempotency_store
from app.config import settings
from app.idempotency import AsyncInMemoryIdempotencyStore
from app.main import app


@pytest.fixture
def client() -> TestClient:
    """Test client fixture."""
    store = AsyncInMemoryIdempotencyStore(window_seconds=settings.idempotency_window_seconds)
    app.dependency_overrides[get_idempotency_store] = lambda: store
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
