import pytest
import pytest_asyncio

from app.core.dependencies import get_email_service
from app.core.rate_limit import rate_limiter
from app.main import app
from tests.support import FakeEmailService


@pytest.fixture(autouse=True)
def fake_email_service():
    fake = FakeEmailService()
    app.dependency_overrides[get_email_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_email_service, None)


@pytest_asyncio.fixture(autouse=True)
async def reset_rate_limits():
    await rate_limiter.reset()
    yield
    await rate_limiter.reset()
