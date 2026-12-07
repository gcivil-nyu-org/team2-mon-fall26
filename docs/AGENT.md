# Connect NYC Agent

The independent `/agent/` page combines an English conversation, live map and linked result cards. The Agent calls read-only Django tools to find official Wi-Fi locations and nearby OpenStreetMap venues. Results appear as the tools finish, before the final response. A hotspot profile can open the Agent with that hotspot selected.

## Local setup

Start from the normal project setup and retain the existing `.env` and database:

```sh
python3 scripts/create_env.py
python3 scripts/configure_agent.py --set-key
docker compose -p connectnyc-poi -f compose.yaml -f compose.agent.yaml up --build -d --wait
```

The configuration helper privately prompts for a DeepSeek API key and saves it in the ignored `.env`. It does not print credentials. Running it without `--set-key` creates the internal service token and keeps any existing model key. Without a model key, the interface explicitly uses **Search mode**: a limited English query parser calls the same real data tools. Search mode is not an LLM and does not simulate model output.

Open `/agent/` on the configured local web port (`WEB_PORT`, currently 8010 in the isolated demo). For example:

> Find Wi-Fi near Bryant Park with a bookstore within 1 km.

The defaults are `DEEPSEEK_MODEL=deepseek-flash` and `DEEPSEEK_BASE_URL=https://api.deepseek.com`, following the current [DeepSeek API documentation](https://api-docs.deepseek.com/). `DEEPSEEK_API_KEY` stays server-side. Restart/recreate the Agent container after changing its environment:

```sh
docker compose -p connectnyc-poi -f compose.yaml -f compose.agent.yaml up -d --force-recreate agent
```

## Components and boundaries

- Django serves the page, validates browser requests and proxies the response stream. `POST /api/agent/chat/` requires Django CSRF protection. The browser never receives model credentials or the internal service token.
- A separate Node service runs Pi's agent loop and DeepSeek tool calling. The optional Compose file makes this service internal-only, with bearer authentication between Django and Node. Existing web/database setup works without this service.
- Agent tools call a fixed Django API base. They cannot select arbitrary hosts, execute shell commands, run SQL or modify user content.
- `/api/agent/locations/` resolves names against the local hotspot and POI catalog. It is not a general address geocoder; unmatched or ambiguous locations need clarification.
- `/api/agent/hotspots/` provides bounded hotspot results, including a real radius cutoff. `/api/agent/hotspots/<id>/` exposes public profile details. `/api/hotspots/<id>/places/` reuses the nearby-places API.
- The service streams `status`, `tool_start`, `tool_end`, `map_update`, `text_delta`, `done` and `error` events. Maps are derived from successful tool responses, not coordinates invented in model text.
- Chat history is kept in the current browser page and bounded in requests. A page reload starts a new conversation. When AI mode is used, submitted messages and relevant public tool results are sent to DeepSeek; private account data is not included.

The Compose web server uses multiple threads so an open chat stream does not prevent the Agent from calling the same Django service. Production deployment needs the Node service, a private network, configured secrets and a reverse proxy that permits streaming without buffering. The local Compose setup does not deploy these changes to AWS.

## Result interpretation and recovery

Distances are calculated by the backend. Nearby venues do not imply Wi-Fi coverage, available seating, quietness or live opening status. Galleries and museums are venues, not a current exhibition schedule. Source metadata and acquisition dates remain available with the results.

Transient read failures have bounded retries; invalid input and an empty result are not retried as transport errors. The run also has a total deadline and tool-call limit. Explicit distance limits are preserved. On model failure, previously fetched results remain useful and the interface identifies the fallback. Stop cancels the active stream and outstanding requests, retaining received text and results. Regular map search remains available when the Agent service is unavailable.

## Validation

All 426 Django tests passed against isolated MySQL, including 24 Agent gateway/data tests. All 21 Node tests passed, including the actual Pi loop with a mocked provider, bounded retries, cancellation, authentication, result validation and comparison map state. An isolated browser fixture checked fragmented streaming, UTF-8, safe rendering, stop/retry, IME input, history limits and scroll/selection preservation.

On December 8, real local browser acceptance verified the map tiles, source-backed cards, marker/card selection and a 390 px viewport without horizontal overflow. Real DeepSeek requests then resolved Bryant Park, searched the official hotspot records, read public details and queried cafes/bookstores. The bookstore request published a hotspot map before the answer finished; a browser request for both categories displayed 18 deduplicated venue records and completed in AI mode. No model key is stored in Git. These are local checks, not production acceptance or a performance benchmark.

To repeat the backend checks, run the Django tests against an isolated test database and `npm ci && npm test` inside `agent-service`. Live DeepSeek acceptance requires a valid configured key; mocked provider tests and Search mode alone do not establish live model acceptance.
