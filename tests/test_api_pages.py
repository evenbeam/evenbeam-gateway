"""The switch of the pages that need no key."""

import pytest

from evenbeam_gateway.config import GatewayConfig


@pytest.mark.parametrize(("value", "shown"), [("false", False), ("true", True)])
def test_the_environment_sets_it(monkeypatch, tmp_path, value, shown):
    monkeypatch.setenv("API_DOCS", value)
    path = tmp_path / "gateway.yaml"
    path.write_text("providers: {}\n")
    assert GatewayConfig.load(path).api_docs is shown


@pytest.mark.parametrize(("shown", "status"), [(True, 200), (False, 404)])
def test_the_pages(make_client, shown, status):
    with make_client(api_docs=shown) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == status
