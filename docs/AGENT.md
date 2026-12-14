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

The defaults are `DEEPSEEK_MODEL=deepseek-flash` and `DEEPSEEK_BASE_URL=https://api.deepseek.com`, following the current [DeepSeek API documentation](https://api-docs.deepseek.com/). `DEEPSEEK_API_KEY` stays server-side. Restart/recreate the web container after changing its environment:

```sh
docker compose -p connectnyc-poi -f compose.yaml -f compose.agent.yaml up -d --force-recreate web
```

## Components and boundaries

- Django serves the page, validates browser requests and proxies the response stream. `POST /api/agent/chat/` requires Django CSRF protection. The browser never receives model credentials or the internal service token.
- An internal Node process runs Pi's agent loop and DeepSeek tool calling in the same deployment image as Django. A supervisor starts both processes, forwards shutdown signals and stops the container if either process fails. Node binds only to loopback port 8090 and requires bearer authentication; only Django's port 8000 is exposed. Existing web/database setup works with the Agent disabled.
- Agent tools call a fixed Django API base. They cannot select arbitrary hosts, execute shell commands, run SQL or modify user content.
- `/api/agent/locations/` shares the map's cached NYC location resolver. With external geocoding explicitly enabled, names and addresses missing from the local catalog can resolve through the configured provider. Ambiguous locations need clarification. See [location search](LOCATION-SEARCH.md) for attribution, caching and rate limits.
- `/api/agent/hotspots/` provides bounded hotspot results, including a hard cutoff for explicit radii and adaptive search when no radius is specified. `/api/agent/hotspots/<id>/` exposes public profile details. `/api/hotspots/<id>/places/` reuses the nearby-places API.
- Each search starts with a short English `preamble`. The expandable activity list tracks `tool_start`, `tool_progress` and `tool_end`. Verified results produce `map_update` events before the final recommendation finishes streaming through `text_delta`. An `answer_reset` replaces a partial draft if another tool is needed or the model fails. Only the finished answer enters conversation history. The existing `status`, `done` and `error` events report run state.
- If a query needs clarification, `location_choices` offers up to five labeled candidates. Click a place, reply with a number, or reply “yes” for a single choice. The next turn sends the original query and candidate ID in `context.location_choice`. Django checks the pair against the active catalog or unexpired geocoder cache before the search resumes with the original preferences. The browser supplies no coordinates. Starting over clears pending choices.
- The `done.search` object keeps a verified location ID, its query and any explicit radius or single venue preference. The page sends it as `context.previous_search` for follow-ups such as “Expand to 2 km” or “What about libraries?”. Django rechecks the location before reuse. Changing locations starts a fresh search. Reloading or starting over clears this page-only memory.
- Both AI and Search mode apply the same distance parser. `.5 km`, `0.5 km` and `a 500-meter radius` all cap a search at 500 m. Street pairs remain intact, and a library system name offers specific branches. See [location search](LOCATION-SEARCH.md#street-intersections).
- Chat history is kept in the current browser page and bounded in requests. A page reload starts a new conversation. When AI mode is used, submitted messages and relevant public tool results are sent to DeepSeek; private account data is not included.

The enabled web server uses two Gunicorn workers with four threads each so an open chat stream does not prevent tool calls back to Django. The pinned Node runtime and locked dependencies are built into the Docker image. The local Compose setup does not itself deploy changes to AWS.

## Dev environment activation

After the development PR is approved and deployed, configure only the integration environment's protected settings:

```text
AGENT_ENABLED=1
AGENT_SERVICE_TOKEN=<random private token>
DEEPSEEK_API_KEY=<private model key>
DEEPSEEK_MODEL=deepseek-flash
DEEPSEEK_BASE_URL=https://api.deepseek.com
GEOCODING_ENABLED=1
```

Generate the internal token with the local helper or a secret generator. Do not put either secret in Git, PR descriptions, screenshots or terminal output. `AGENT_ENABLED` defaults to 0; enabling it without the token fails startup with a clear error. A missing model key uses the explicitly labeled Search mode. External geocoding defaults off and requires reviewing the provider policy linked above.

The entrypoint fixes internal Django/Node URLs to loopback. When `DJANGO_BEHIND_HTTPS_PROXY=1`, internal tool calls set the forwarded HTTPS scheme accepted by Django so they do not redirect to a nonexistent local TLS listener. Keep the actual load balancer/proxy configuration consistent with that setting. Verify that the public reverse proxy allows streaming without buffering; check the Agent status endpoint and one complete live request after deployment.

## Result interpretation and recovery

Distances are calculated by the backend. Nearby venues do not imply Wi-Fi coverage, available seating, quietness or live opening status. Galleries and museums are venues, not a current exhibition schedule. Source metadata and acquisition dates remain available with the results.

On a throttled location response (HTTP 429), the Agent waits for the longer of the service cooldown and `Retry-After`. It retries once when that wait is positive, at most three seconds and fits the remaining run time. Longer waits and provider outages offer manual retry. Empty searches and invalid input never trigger automatic retries. Stop cancels pending waits and requests. Explicit radius limits stay in effect. If the model fails, the map retains verified results and the interface identifies the fallback.

## Validation

On December 14 the local search fixes passed 471 Django tests on MySQL and 44 Node tests. In the local browser, changing a Bryant Park search from 500 m to 2 km updated both the preamble and the map. Selecting option 5 for Blue Bottle Coffee and asking “What about libraries?” kept the branch at 54 West 40th Street and the 500 m radius. Branch matching uses migration `places.0002`. See [location search](LOCATION-SEARCH.md) for the bundled data needed at deployment.

The shared location-search increment passed **463 Django tests on isolated MySQL**, with **99% coverage**, and **34 Node tests inside the deployment image**. Checks include geocoder caching/rate limits, concurrent workers, radius boundaries, filter combinations, ambiguous locations, explicit-radius enforcement, current-distance preservation and supervisor shutdown. Formatting, lint, Django checks and migration consistency passed.

The earlier Agent implementation passed 426 Django and 21 Node tests. Its isolated browser fixture checked fragmented streaming, UTF-8, safe rendering, stop/retry, IME input, history limits and scroll/selection preservation.

On December 8, real local browser acceptance verified the map tiles, source-backed cards, marker/card selection and a 390 px viewport without horizontal overflow. Real DeepSeek requests then resolved Bryant Park, searched the official hotspot records, read public details and queried cafes/bookstores. The bookstore request published a hotspot map before the answer finished; a browser request for both categories displayed 18 deduplicated venue records and completed in AI mode. No model key is stored in Git. These are local checks, not production acceptance or a performance benchmark.

The final supervised image was also checked through the browser with real DeepSeek: Empire State Building resolved successfully, adaptive discovery returned nearby hotspots and bookstore cards, and a separate explicit 1 km request retained that boundary and showed Bryant Park at 628 m even after fetching its details. These checks used the local 36-hotspot sample and 4,082 POIs; they are not production acceptance.

To repeat the backend checks, run Django tests against an isolated test database with `GEOCODING_ENABLED=0` so mocked provider tests never call the public geocoder, and run `npm ci && npm test` inside `agent-service`. Live DeepSeek acceptance requires a valid configured key; mocked provider tests and Search mode alone do not establish live model acceptance.
