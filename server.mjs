import express from "express";
import { DatabaseSync } from "node:sqlite";
import { randomBytes, createHash, scrypt, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";
import { z } from "zod";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { profile, tools, run } from "./commerce.mjs";
import { chat } from "./agent.mjs";
const db = new DatabaseSync(process.env.DB_PATH || "twiggy.db");
db.exec(
  "CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,salt TEXT,password BLOB,state TEXT); CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY,uid INTEGER,expires INTEGER)",
);
const sql = (s) => db.prepare(s),
  random = () => randomBytes(32).toString("hex"),
  hash = (t) => createHash("sha256").update(t).digest("hex");
const app = express();
app.use(express.json({ limit: "16kb" }), express.static("public"));
app.use((req, res, next) => {
  res.set("Cache-Control", "no-store");
  if (
    req.headers.origin &&
    new URL(req.headers.origin).host !== req.headers.host
  )
    return res.sendStatus(403);
  next();
});
app.post(["/api/eval/token", "/api/signup", "/api/login"], async (req, res) => {
  let uid;
  if (req.path === "/api/eval/token") uid = create(profile.parse(req.body));
  else {
    let { email, password } = z
      .object({
        email: z.email().max(254).toLowerCase(),
        password: z.string().min(8).max(128),
      })
      .parse(req.body);
    let row = sql("SELECT * FROM users WHERE email=?").get(email),
      salt = row?.salt || random();
    let key = await promisify(scrypt)(password, salt, 64);
    if (req.path === "/api/login") {
      if (!row || !timingSafeEqual(row.password, key))
        return res.status(401).json({ error: "Invalid credentials" });
      uid = row.id;
    } else uid = create(profile.parse(req.body), email, salt, key);
  }
  let token = random();
  sql("INSERT INTO sessions VALUES(?,?,?)").run(
    hash(token),
    uid,
    Date.now() + 86400000,
  );
  res.json({ token });
});
function create(profile, email = null, salt = null, key = null) {
  return sql(
    "INSERT INTO users(email,salt,password,state) VALUES(?,?,?,?)",
  ).run(email, salt, key, JSON.stringify({ profile, cart: [], orders: [] }))
    .lastInsertRowid;
}
app.use((req, res, next) => {
  let token = req.headers.authorization?.match(/^Bearer (\S+)$/i)?.[1];
  let row =
    token &&
    sql("SELECT uid FROM sessions WHERE hash=? AND expires>?").get(
      hash(token),
      Date.now(),
    );
  if (!row)
    return res
      .status(401)
      .set("WWW-Authenticate", "Bearer")
      .json({ error: "Sign in required" });
  req.act = (fn) => {
    const previous = sql("SELECT state FROM users WHERE id=?").get(
      row.uid,
    ).state;
    let u = JSON.parse(previous);
    let value = fn(u);
    const nextState = JSON.stringify(u);
    if (nextState !== previous)
      sql("UPDATE users SET state=? WHERE id=?").run(nextState, row.uid);
    return value;
  };
  next();
});
app.get("/api/me", (req, res) =>
  res.json(
    req.act((u) => ({
      profile: u.profile,
      cart: run(u, "view_cart"),
      latest: u.orders.length ? run(u, "track_order") : null,
    })),
  ),
);
app.get("/api/events", (req, res) => {
  res.type("text/event-stream");
  let previous;
  function push() {
    let state = req.act((u) =>
      JSON.stringify({
        cart: u.cart,
        order: u.orders.length ? run(u, "track_order") : null,
      }),
    );
    if (state !== previous) res.write("data: " + state + "\n\n");
    previous = state;
  }
  push();
  let interval = setInterval(push, 3000);
  res.on("close", () => clearInterval(interval));
});
app.post("/api/chat", async (req, res) => {
  let text = z.string().trim().min(1).max(500).parse(req.body.message);
  res.type("application/x-ndjson");
  const send = (x) => res.write(JSON.stringify(x) + "\n");
  let reply;
  try {
    reply = req.act((u) => chat(u, text, send));
  } catch (e) {
    reply =
      e instanceof z.ZodError
        ? "Please check the requested quantity or filters."
        : e.message;
  }
  for (let word of reply.split(" ")) {
    send({ delta: word + " " });
    await new Promise((r) => setTimeout(r, 12));
  }
  res.end();
});
app.post("/api/:tool", (req, res) =>
  res.json(req.act((u) => run(u, req.params.tool, req.body || {}))),
);
app.post("/mcp", async (req, res) => {
  let server = new McpServer({ name: "twiggy", version: "1.0.0" });
  for (let [name, t] of Object.entries(tools)) {
    server.registerTool(
      name,
      {
        description: t.description,
        inputSchema: t.input,
        outputSchema: t.output,
      },
      async (args) => {
        try {
          let result = req.act((u) => t.output.parse(run(u, name, args)));
          return {
            content: [{ type: "text", text: JSON.stringify(result) }],
            structuredContent: result,
          };
        } catch (e) {
          return {
            isError: true,
            content: [{ type: "text", text: e.message }],
          };
        }
      },
    );
  }
  let transport = new StreamableHTTPServerTransport({
    sessionIdGenerator: undefined,
    enableJsonResponse: true,
  });
  res.on("close", () => server.close());
  await server.connect(transport);
  await transport.handleRequest(req, res, req.body);
});
app.all("/mcp", (req, res) => res.sendStatus(405));
app.use((err, req, res, next) =>
  res.status(400).json({
    error:
      err instanceof z.ZodError
        ? "Check your profile or input fields"
        : err.code
          ? "Request failed or email taken"
          : err.message,
  }),
);
export const listener = app.listen(Number(process.env.PORT ?? 3000));
