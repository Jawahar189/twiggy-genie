# Twiggy · Genie

[Live Genie](https://twiggy-genie-rosy-zeta.vercel.app) · [API docs](https://twiggy-genie-rosy-zeta.vercel.app/docs)

For remote MCP tests use `https://twiggy-genie-rosy-zeta.vercel.app/mcp` and create a bearer token on the same host via `POST /api/eval/token`. Use synthetic profiles and addresses for the public demo.

A food-ordering demo for six Indian cities. FastAPI serves a web assistant, commerce API and authenticated Streamable HTTP MCP endpoint. SQLite keeps carts and simulated orders between restarts. The [exam dataset](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) supplies 120 restaurants, 3,000 dishes and 40 intents. JSON files are included.

## Run locally

Use Python 3.12, Node 24.13+ or 26 and npm. No API key needed. On Windows, double-click **run.bat**. Option 1 starts the app, option 2 runs all checks, and option 6 creates an MCP test token. Use the URL printed by the launcher. It selects port 3001 when another app occupies 3000.

For manual setup on macOS or Linux, run these commands from the repository root.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm ci
npm start
```

Open [Genie](http://localhost:3000). Create a Bengaluru vegetarian profile with peanut allergy and ₹500 budget. Try “something spicy under ₹300 in 30 minutes, no peanuts”, “less spicy”, “review cart”, then “yes”. Use “clear” before a different request. Try “my usual” after ordering. Speech input uses browser recognition where available, and speech output is optional. Limited Hinglish commands include “haan”, “nahi” and “teekha”.

## Project layout

| Directory | Purpose |
| --- | --- |
| backend/app | FastAPI entry point, database, models, schemas and routes |
| backend/app/services | Commerce, diet and allergen checks, confirmation and lifecycle |
| backend/app/mcp | Streamable HTTP server and shared typed tool registry |
| backend/app/agent | Deterministic dialogue decisions, context and response text |
| frontend/src | Browser pages, cart component, styles and API client |
| data | Original JSON catalogue and sample intents |
| scripts | Database seeding and runtime helpers |
| evals | Python scorer and [per-case results](evals/results.json) |
| tests | Python tests, TypeScript SDK client via JavaScript, and Playwright checkout |

The server refreshes the catalogue on startup without deleting users or orders. To refresh manually, run `python -m scripts.seed_database` in the activated virtual environment. API documentation is available at **/docs**. The static frontend needs no build step.

## Connect an MCP client

In PowerShell, create a fresh test user.

```powershell
$base = 'https://twiggy-genie-rosy-zeta.vercel.app'
$profile = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$token = (Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType application/json -Body $profile).token
$token
```

In MCP Inspector select **Streamable HTTP** with the proxy transport, enter `https://twiggy-genie-rosy-zeta.vercel.app/mcp`, and set the Authorization header to `Bearer <token>`. For local testing, change both URLs to the same local host and port. Tokens expire after 24 hours. Use the same token for every step. No SSE GET session is needed for this stateless MCP transport. `npm test` includes an official SDK client that connects over HTTP.

| Tool | Example arguments |
| --- | --- |
| search_restaurants | `{"cuisine":"South Indian","veg":true,"max_price":400,"min_rating":4,"max_eta":60}` |
| get_menu | `{"restaurant_id":"R001"}` |
| add_to_cart | `{"dish_id":"D0001","quantity":1}` |
| view_cart | `{}` |
| preview_order | `{}` |
| place_order | `{"confirmation_id":"<from preview>"}` |
| track_order | `{}` for latest or `{"order_id":"<id>"}` |
| cancel_order | `{"order_id":"<id>"}` |

Search returns restaurants and up to 40 ranked dish matches. Use get_menu for all available dishes at a restaurant. Search and menu also accept query, diet, min_spice, max_spice and exclude_allergens. Set `set:true` for absolute quantities, including zero to remove. A swap accepts replace_dish_id. Display the preview and wait for consent. If place_order returns requires_extra_confirmation, ask again before submitting the new confirmation_id.

The JSON API accepts the same payloads at `POST /api/<tool_name>`. Use `GET /api/me` for the profile, cart and latest order. Signup accepts the test profile plus address, email and password (8–128 characters) at `POST /api/signup`. Login accepts email and password at `POST /api/login`. Both return a bearer token. See [architecture](ARCHITECTURE.md) for lifecycle, trust boundaries and assumptions.

## Verification

```sh
npm test
npm run eval
npm run browser
```

The browser smoke test uses installed Edge by default. Set BROWSER_CHANNEL to chrome for Chrome. Tests and evals start isolated servers with in-memory databases.

| Local run on Python 3.12 and Node 26 | Result |
| --- | ---: |
| Service and integration tests | 4/4 |
| Sample tasks passed | 35/40 (87.5%) |
| Detected constraint violations | 0 |
| Mean tool calls per first turn | 2.70 |
| Mean chat latency including streamed reply | 397 ms |
| Model API cost | $0 |

The eval creates one fresh user per intent, sends the supplied text over HTTP and inspects tool events, response, persisted cart and order state. It checks expected clarification, refusal, preview, limits and diet/allergen tags. Latency excludes provisioning and verification. Repeated prompts count separately. The score measures these assertions only. The high-value checkout, replay protection and actual yes turns have separate tests. Edge completed signup, two portions and checkout at ₹544.

Cases 5, 15, 20, 29 and 34 failed. Pune had no paneer biryani for the office order. Delhi and Pune had no open chicken biryani match. Mumbai and Hyderabad lacked an available dessert under the cap. Genie asks for a different dish and these remain misses. Case 6 names a restaurant absent in the city, so a separate test checks that search omits injected descriptions. During review, quantity edits could exceed an earlier explicit cap. The edit path now checks the proposed total first and a regression test covers it.

## Deployment

### Vercel

The linked GitHub production branch is `main`. Vercel builds FastAPI from `app.py` and the root `requirements.txt`. Keep the root pins in sync with `backend/requirements.txt`. The frontend and catalogue ship in the same function. The deployed demo uses a **private** Vercel Blob store for account, session, cart and order state. Configure `BLOB_READ_WRITE_TOKEN` via the storage integration and `TWIGGY_STORE_ID` with the store ID. Keep both server-side. The public demo does not import local accounts.

For a separate deployment, you can instead set `DATABASE_URL` to a PostgreSQL connection string and install the root requirements. PostgreSQL takes precedence. Switching stores does not migrate data. Use separate storage for previews. For isolated, disposable preview tests only, set `DB_PATH=:memory:` in the preview environment. Such previews can lose data between requests.

### Local Docker

```sh
docker compose up --build
```

Use one persistent Python service with a writable volume at /storage. Set PORT and DB_PATH as needed. Terminate HTTPS at the host, preserve the Host header and disable response buffering for chat and events. This is an exam demo. Before broad public use, add rate limits, session revocation and cleanup for anonymous evaluation accounts. Orders are simulated. The planner is rule-based and can miss unfamiliar wording.
