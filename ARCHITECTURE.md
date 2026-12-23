# Twiggy architecture

```text
Browser ── POST /api/chat ── Genie planner ──┐
Browser ←─ GET /api/events (SSE)           │
MCP client ── POST /mcp ── Python SDK ──────┼── run(user, tool, args)
REST client ── POST /api/:tool ────────────┘         │
                                            JSON catalogue + SQLite
```

## Trust boundaries

Production runs on Vercel. The catalogue is loaded from bundled JSON into in-memory SQLite. Durable data lives in private Vercel Blob documents. Account records use a hashed email key or a random evaluation ID. Session documents use a token digest. Reads bypass the CDN cache. Each changed user document is written with the ETag read at the beginning of the operation. A concurrent change rejects the stale write and the caller must review the cart again. The optional PostgreSQL adapter uses a transaction with SELECT FOR UPDATE instead. The SQLite persistence description below applies to local runs.

FastAPI resolves the bearer token to a user before any commerce operation. The evaluation endpoint creates a new identity every time. Login uses salted scrypt and timing-safe comparison. Session tokens contain 32 random bytes and only their SHA-256 digests are stored. The UI keeps a token in session storage. Sign-out clears session storage for that tab. Tokens expire in 24 hours.

SQLite stores the seeded catalogue, users, login data and sessions. The server indexes restaurants and dishes in memory after seeding. Each user owns a JSON document containing their profile, cart, pending preview, conversational filters and order snapshots. Each tool call or chat turn runs inside a SQLite BEGIN IMMEDIATE transaction. A process lock protects the shared connection. Errors roll back the operation. Streaming begins after commit so a slow browser does not hold a database lock. Run one replica with a persistent volume. For scale, move orders and line items into indexed tables.

## Checkout invariant

Only preview_order can start checkout. The server stores a random ID with a five-minute deadline inside the current user's document. Every cart mutation invalidates it. A new preview replaces it. place_order checks the ID and deadline and recomputes the snapshot using server prices and eligibility. A total above ₹2,000 or above the default budget consumes the first ID and issues a second one with the original deadline. Success records one order, clears the cart and consumes the ID.

This belongs in code because a client may skip the dialogue, invent IDs or repeat a request. Genie binds a yes turn to its last preview. External clients are responsible for asking their user before calling place_order. A valid token and preview prove a sequence of calls, not human intent.

## Agent decisions

Genie uses a deterministic intent parser. It calls the MCP handlers directly within the process and emits tool events and reply chunks over NDJSON. No model key is required. A missing target or vague request prompts one question. A concrete request searches eligible dishes, ranks by rating then ETA, edits one restaurant's cart and previews. The most recent item anchors quantity changes. Milder swaps lower the spice ceiling. “My usual” replays the last non-cancelled order through the same validators. Unsupported phrasing may require rewording.

Restaurant descriptions are discarded before search. Catalogue strings never enter an instruction interpreter. The browser renders strings with textContent. Dietary rules intersect profile and request filters. Unknown allergens fail closed. Dataset tags and selected ingredient aliases cannot verify real kitchen practices.

## Delivery

ETA uses prep_minutes plus straight-line distance at 20 km/h rounded up to whole travel minutes. Cart ETA is the slowest line. Supply lat and lng for a delivery point. Otherwise the app uses a fixed city centre. Address text is saved without geocoding. is_open is authoritative.

The simulator derives status from elapsed time, advancing every 30 seconds from PLACED through ACCEPTED, PREPARING and OUT_FOR_DELIVERY to DELIVERED. Cancellation is allowed during the first two states. An authenticated event stream samples every three seconds and sends changes to the browser. Simulated time is independent of the quoted ETA.
