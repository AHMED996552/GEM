"""Pytest test configuration and fixtures placeholder."""
import pytest
from fastapi.testclient import TestClient

from app.api.chat import get_idempotency_store, get_rate_limit_store, rate_limiter
from app.config import settings
from app.idempotency import AsyncInMemoryIdempotencyStore
from app.main import app
from app.rate_limit import AsyncInMemoryRateLimiter


@pytest.fixture
def client() -> TestClient:
    """Test client fixture."""
    store = AsyncInMemoryIdempotencyStore(window_seconds=settings.idempotency_window_seconds)
    rate_limiter.clear()
    app.dependency_overrides[get_idempotency_store] = lambda: store
    app.dependency_overrides[get_rate_limit_store] = lambda: AsyncInMemoryRateLimiter(rate_limiter)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    rate_limiter.clear()
