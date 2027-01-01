"""Egress policy: which providers a request may reach.

- ``local-only``: only providers marked ``local: true`` (inside the
  deployment). Every other provider returns 403. This is the technical
  basis of the claim "evaluation data stays on the host".
- ``allowlist``: local providers, plus remote providers whose base URL host
  is in ``egress.allowlist``.

A cloud model of Ollama is not local: Ollama sends its text to ollama.com.
"""

from __future__ import annotations

from urllib.parse import urlparse

from .config import EgressConfig, ProviderConfig


class EgressPolicy:
    def __init__(self, config: EgressConfig) -> None:
        self.config = config

    @property
    def mode(self) -> str:
        return self.config.mode

    def allows(self, provider: ProviderConfig) -> bool:
        if provider.local:
            return True
        return self.allows_host(urlparse(provider.base_url).hostname or "")

    def allows_host(self, host: str) -> bool:
        """For text that leaves the deployment, also through a local server."""
        return self.config.mode != "local-only" and host in self.config.allowlist
