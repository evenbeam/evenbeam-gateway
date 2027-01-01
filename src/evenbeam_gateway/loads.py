"""Tells a model that answers from memory from one that must load first."""

from __future__ import annotations

from collections import Counter

from .models import RequestContext


class ModelLoads:
    """A local model that nobody used for some minutes leaves the memory. The
    next request waits until it is back: that time is not the speed of the
    model. Ollama reports a load time for each answer, also for a model in
    memory, so the gateway asks first which models are there.
    """

    def __init__(self) -> None:
        # Requests that wait for a model, by provider and model.
        self._waiting: Counter[tuple[str, str]] = Counter()

    async def begin(self, context: RequestContext) -> None:
        """Call before the request goes to the provider."""
        name = self._name(context)
        # A request that comes while the model loads waits for it as well.
        context.cold = self._waiting[name] > 0 or not await context.provider.is_loaded(
            context.upstream_model
        )
        if context.cold:
            self._waiting[name] += 1

    def end(self, context: RequestContext) -> None:
        """Call at the first token, or at the end of the request."""
        name = self._name(context)
        if context.cold and not context.load_ended:
            context.load_ended = True
            self._waiting[name] -= 1
            if self._waiting[name] <= 0:
                del self._waiting[name]

    @staticmethod
    def _name(context: RequestContext) -> tuple[str, str]:
        return context.provider.name, context.upstream_model
