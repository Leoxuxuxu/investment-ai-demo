import pytest

from src.app import app
from src.api.routes import get_current_user


@pytest.fixture
def authenticated_user_a():
    previous = app.dependency_overrides.copy()

    app.dependency_overrides[get_current_user] = (
        lambda: {"username": "user_a"}
    )

    try:
        yield
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)