"""A cloud model of Ollama leaves the computer: ``local-only`` refuses it."""

import pytest
from conftest import RAW

ADMIN = {"Authorization": f"Bearer {RAW['admin']}"}
MESSAGES = [{"role": "user", "content": "private text"}]
LOCAL_ONLY = {"mode": "local-only"}
# A copy with a name of its own shows only in the list of the server.
COPY = {"name": "my-model:latest", "remote_host": "https://ollama.com:443"}


class TestCloudModels:
    @staticmethod
    def sent(upstreams) -> list[str]:
        """The requests with text that reached a server."""
        return [r.url.path for r in upstreams.requests if r.method == "POST"]

    @pytest.mark.parametrize(
        "model",
        ["gpt-oss:120b-cloud", "qwen3-coder:cloud", "GLM:Cloud", "my-model"],
    )
    @pytest.mark.parametrize(
        ("path", "body"),
        [
            ("/v1/chat/completions", {"messages": MESSAGES}),
            ("/api/chat", {"messages": MESSAGES, "stream": False}),
            ("/api/generate", {"prompt": "private text"}),
            ("/api/embed", {"input": "private text"}),
        ],
    )
    def test_local_only_refuses(self, make_client, upstreams, model, path, body):
        upstreams.cloud_models = [COPY]
        with make_client(egress=LOCAL_ONLY) as client:
            answer = client.post(path, json={"model": model, **body}, headers=ADMIN)
        assert answer.status_code == 403
        assert answer.json()["error"]["code"] == "egress_blocked"
        assert self.sent(upstreams) == []

    def test_an_alias_of_a_cloud_model(self, make_client, upstreams):
        models = {"safe": {"provider": "ollama", "model": "gpt-oss:120b-cloud"}}
        with make_client(egress=LOCAL_ONLY, models=models) as client:
            answer = client.post(
                "/v1/chat/completions",
                json={"model": "safe", "messages": MESSAGES},
                headers=ADMIN,
            )
        assert answer.status_code == 403
        assert self.sent(upstreams) == []

    def test_the_allowlist_opens_them(self, make_client, upstreams):
        body = {"model": "gpt-oss:120b-cloud", "messages": MESSAGES}
        for hosts, status in ((["api.groq.com"], 403), (["ollama.com"], 200)):
            egress = {"mode": "allowlist", "allowlist": hosts}
            with make_client(egress=egress) as client:
                answer = client.post("/v1/chat/completions", json=body, headers=ADMIN)
            assert answer.status_code == status

    def test_lists_do_not_offer_them(self, make_client, upstreams):
        upstreams.cloud_models = [COPY, {"name": "qwen3-coder:cloud"}]
        with make_client(egress=LOCAL_ONLY) as client:
            tags = client.get("/api/tags", headers=ADMIN).json()["models"]
            models = client.get("/v1/models", headers=ADMIN).json()["data"]
        names = {item["name"] for item in tags} | {item["id"] for item in models}
        assert "qwen2.5:7b" in names
        assert not names & {"my-model:latest", "qwen3-coder:cloud"}

    def test_a_local_model_works(self, make_client, upstreams):
        with make_client(egress=LOCAL_ONLY) as client:
            answer = client.post(
                "/v1/chat/completions",
                json={"model": "phi3:mini", "messages": MESSAGES},
                headers=ADMIN,
            )
        assert answer.status_code == 200
