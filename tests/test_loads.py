"""The time that a cold model needs to load is not the speed of the model."""

import asyncio
import json
from types import SimpleNamespace

import pytest
from conftest import auth

from evenbeam_gateway.loads import ModelLoads

LOAD_S = 0.002
CHAT = {"messages": [{"role": "user", "content": "hi"}]}


class TestColdModel:
    def times(self, make_client, upstreams, loaded: list[str]) -> dict:
        upstreams.loaded = loaded
        upstreams.load_duration = int(LOAD_S * 1e9)
        body = {
            **CHAT,
            "model": "qwen2.5:7b",
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        with make_client() as client:
            answer = client.post("/v1/chat/completions", json=body, headers=auth("ci"))
        events = [x[6:] for x in answer.text.split("\n\n") if x.startswith("data: {")]
        return json.loads(events[-1])["x_evenbeam"]

    def test_a_cold_model_reports_its_load_apart(self, make_client, upstreams):
        times = self.times(make_client, upstreams, loaded=[])
        assert times["load_s"] == pytest.approx(LOAD_S)
        assert times["first_token_s"] >= 0 and times["upstream_s"] >= 0

    def test_a_warm_model_keeps_its_whole_time(self, make_client, upstreams):
        """Ollama reports a load time for a model in memory as well."""
        assert self.times(make_client, upstreams, ["qwen2.5:7b"])["load_s"] == 0

    def test_a_complete_answer_has_the_load_in_a_header(self, make_client, upstreams):
        upstreams.loaded, upstreams.load_duration = [], int(LOAD_S * 1e9)
        body = {**CHAT, "model": "qwen2.5:7b"}
        with make_client() as client:
            cold = client.post("/v1/chat/completions", json=body, headers=auth("ci"))
            upstreams.loaded = ["qwen2.5:7b"]
            warm = client.post("/v1/chat/completions", json=body, headers=auth("ci"))
        assert float(cold.headers["X-Load-Seconds"]) == pytest.approx(LOAD_S)
        assert "X-Load-Seconds" not in warm.headers


class TestModelLoads:
    class Provider:
        name = "ollama"

        def __init__(self) -> None:
            self.loaded = False

        async def is_loaded(self, model: str) -> bool:
            return self.loaded

    def context(self, provider):
        return SimpleNamespace(
            provider=provider, upstream_model="m", cold=False, load_ended=False
        )

    def test_a_request_during_the_load_waits_for_it_too(self):
        async def play() -> list[bool]:
            loads, provider = ModelLoads(), self.Provider()
            first, second, third = (self.context(provider) for _ in range(3))
            await loads.begin(first)
            # Ollama lists the model before it is ready.
            provider.loaded = True
            await loads.begin(second)
            loads.end(first)
            loads.end(first)
            loads.end(second)
            await loads.begin(third)
            return [first.cold, second.cold, third.cold]

        assert asyncio.run(play()) == [True, True, False]
