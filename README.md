# Twiggy · Genie

A food-ordering demo for six Indian cities. Express serves a web assistant, commerce API and authenticated Streamable HTTP MCP endpoint. SQLite keeps carts and simulated orders between restarts. The [exam dataset](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) supplies 120 restaurants, 3,000 dishes and 40 intents. JSON files are included.

## Run locally

Use Node 24.13+ or 26 and npm. No API key needed.

```sh
npm ci
npm start
```

Open [Genie](http://localhost:3000). Create a Bengaluru vegetarian profile with peanut allergy and ₹500 budget. Try “something spicy under ₹300 in 30 minutes, no peanuts”, “less spicy”, “review cart”, then “yes”. Use “clear” before a different request. Try “my usual” after ordering. Speech input uses browser recognition where available, and speech output is optional. Limited Hinglish commands include “haan”, “nahi” and “teekha”.

## Connect an MCP client

In PowerShell, create a fresh test user.

```powershell
$base = 'http://localhost:3000'
$profile = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$token = (Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType application/json -Body $profile).token
$token
```

In MCP Inspector select **Streamable HTTP** with the proxy transport, enter `http://localhost:3000/mcp`, and set the Authorization header to `Bearer <token>`. Replace the host for a deployment. Tokens expire after 24 hours. Use the same token for every step. No SSE GET session is needed for this stateless MCP transport. `npm test` includes an official SDK client that connects over HTTP.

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
node browser.mjs
```

The browser smoke test uses installed Edge by default. Set BROWSER_CHANNEL to chrome for Chrome. Tests and evals start isolated servers with in-memory databases.

| Local run on Node 26.15.1 | Result |
| --- | ---: |
| Integration tests | 4/4 |
| Sample tasks passed | 35/40 (87.5%) |
| Detected constraint violations | 0 |
| Mean tool calls per first turn | 2.70 |
| Mean chat latency including streamed reply | 243 ms |
| Model API cost | $0 |

The eval creates one fresh user per intent, sends the supplied text over HTTP and inspects tool events, response, persisted cart and order state. It checks expected clarification, refusal, preview, limits and diet/allergen tags. Latency excludes provisioning and verification. Repeated prompts count separately. The score measures these assertions only. The high-value checkout, replay protection and actual yes turns have separate tests. Edge completed signup, two portions and checkout at ₹544.

Cases 5, 15, 20, 29 and 34 failed. Pune had no paneer biryani for the office order. Delhi and Pune had no open chicken biryani match. Mumbai and Hyderabad lacked an available dessert under the cap. Genie asks for a different dish and these remain misses. Case 6 names a restaurant absent in the city, so a separate test checks that search omits injected descriptions. During review, quantity edits could exceed an earlier explicit cap. The edit path now checks the proposed total first and a regression test covers it.

## Deployment

```sh
docker build -t twiggy .
docker run --rm -p 3000:3000 -v twiggy-data:/storage twiggy
```

Use one persistent Node service with a writable volume at /storage. Set PORT and DB_PATH as needed. Terminate HTTPS at the host, preserve the Host header and disable response buffering for chat and events. This is an exam demo. Before broad public use, add rate limits, session revocation and cleanup for anonymous evaluation accounts. Orders are simulated. The planner is rule-based and can miss unfamiliar wording.
