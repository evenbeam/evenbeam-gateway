# Changelog

## 1.1.0

### Added
- `GET /api/ps`: the names of the local models that are in memory, if the key may use them.
- A local model that is not in memory: the gateway sees it before the request (`/api/ps`) and reports the seconds of its load apart (`load_s` in `x_evenbeam`, header `X-Load-Seconds`). The time with the provider and the time to the first token do not include it.
- Provider keys in the admin API. The gateway stores them encrypted (`GATEWAY_SECRET_FILE`, default `secret.key` next to `GATEWAY_STATE_FILE`) and never returns them.
- Admin API for providers with the API of OpenAI, their models, and the address of Ollama. A change applies to the next request. A server on this computer (vLLM, LM Studio) is local: the egress mode `local-only` allows it.
- `PUT /admin/egress` also changes the mode. `EGRESS_LOCKED=true` keeps the mode of the installation.

### Security
- `API_DOCS=false` closes the pages `/docs`, `/redoc` and `/openapi.json`.
- A key can have an end (`expires_at`). Two keys of one service can work side by side, so a key changes without a stop.
- The image is built from `uv.lock` with the hash of every package, and from a base image with a fixed digest.
- A cloud model of Ollama is outside the deployment: `local-only` refuses it and the lists of models do not show it. To use one, add `ollama.com` to the allowlist.

### Fixed
- `/api/tags` lists the models of the other providers when Ollama does not answer.
- The image owns `/var/lib/evenbeam-gateway`. Before, the gateway could not save a change to a Docker volume.


## 1.0.0 (2026-12-22)

### Changed
- Renamed to Evenbeam: the repository is `evenbeam-gateway` (was `llmops-gateway`), the package is `evenbeam_gateway` and the command is `evenbeam-gateway`. The usage chunk of a streamed answer has `x_evenbeam` (was `x_llmops`). The configuration folder in the image is `/etc/evenbeam-gateway`.
- README: shorter language note.

## 0.1.0 (Stage 1: one person, one agent)

### Added
- `GET /admin/providers` (key status, never the key) and `PUT /admin/egress` (allowlist, kept in `GATEWAY_STATE_FILE`).
- The usage chunk of a streamed answer has `x_llmops: {upstream_s, first_token_s}`.
- `/api/tags` gives the upstream model and provider of an alias.
- Waits for the Retry-After of a rate limit, up to `max_retry_wait_s`.
