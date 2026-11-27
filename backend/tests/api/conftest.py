"""The endpoint tests check behaviour, not access control: access control
is replaced by an allow-all stand-in, except in tests marked
`auth_real` (tests/api/test_auth.py), which exercise the real checks."""

import pytest

from app.api.auth import require_admin, require_workspace_access
from app.main import app


def pytest_configure(config):
    config.addinivalue_line("markers", "auth_real: run with the real access control, without stand-ins")


@pytest.fixture(autouse=True)
def _allow_all_access(request):
    if request.node.get_closest_marker("auth_real"):
        yield
        return
    app.dependency_overrides[require_workspace_access] = lambda workspace_id: workspace_id
    app.dependency_overrides[require_admin] = lambda: None
    yield
    app.dependency_overrides.pop(require_workspace_access, None)
    app.dependency_overrides.pop(require_admin, None)
