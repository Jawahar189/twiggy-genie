import { test, after } from "node:test";
import assert from "node:assert/strict";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { base, listener, api, session } from "./fixture.mjs";
import { run } from "./commerce.mjs";
import data from "./data/twiggy_genie_v1/dishes.json" with { type: "json" };
import restaurants from "./data/twiggy_genie_v1/restaurants.json" with { type: "json" };
after(() => listener.close());
const p = { city: "Bengaluru", diet: "veg", allergens: [], budget: 500 };
test("MCP stateless HTTP, user isolation and two approvals", async () => {
  assert.equal((await fetch(base + "/mcp", { method: "POST" })).status, 401);
  let { token } = await api("eval/token", p);
  let client = new Client({ name: "smoke", version: "1" });
  await client.connect(
    new StreamableHTTPClientTransport(new URL(base + "/mcp"), {
      requestInit: { headers: { Authorization: "Bearer " + token } },
    }),
  );
  let call = (name, args = {}) => client.callTool({ name, arguments: args });
  assert.equal((await client.listTools()).tools.length, 8);
  assert.ok(
    (await call("get_menu", { restaurant_id: "R001" })).structuredContent.dishes
      .length,
  );
  assert.ok(
    (await call("search_restaurants")).structuredContent.restaurants.length,
  );
  await call("add_to_cart", { dish_id: "D0001", quantity: 10 });
  let preview = async () =>
    (await call("preview_order")).structuredContent.confirmation_id;
  let place = (confirmation_id) => call("place_order", { confirmation_id });
  let id = await preview();
  await call("add_to_cart", { dish_id: "D0001" });
  assert.ok((await place(id)).isError);
  let second = (await place(await preview())).structuredContent;
  assert.equal(second.requires_extra_confirmation, true);
  let other = await session(p);
  await assert.rejects(
    other("place_order", { confirmation_id: second.confirmation_id }),
  );
  let o = (await place(second.confirmation_id)).structuredContent;
  assert.equal(o.status, "PLACED");
  assert.ok((await place(second.confirmation_id)).isError);
  await assert.rejects(other("track_order", { order_id: o.order_id }));
  assert.equal(
    (await call("cancel_order")).structuredContent.status,
    "CANCELLED",
  );
  await client.close();
});
test("closed, diet, allergen, expired, lifecycle and injection", () => {
  let u = { profile: p, cart: [], orders: [] };
  let add = (d) => run(u, "add_to_cart", { dish_id: d.id });
  assert.throws(
    () =>
      add(
        data.find((d) => d.restaurant_id === "R001" && d.veg_type === "nonveg"),
      ),
    /diet/,
  );
  assert.throws(
    () =>
      add(
        data.find((d) =>
          restaurants.some((r) => r.id === d.restaurant_id && !r.is_open),
        ),
      ),
    /closed/,
  );
  u.profile = { ...p, allergens: ["peanuts"] };
  assert.throws(
    () =>
      add(
        data.find(
          (d) =>
            d.allergens.includes("peanut") &&
            restaurants.some(
              (r) => r.id === d.restaurant_id && r.city === p.city && r.is_open,
            ),
        ),
      ),
    /allergens/,
  );
  assert.ok(
    !JSON.stringify(run(u, "search_restaurants")).includes("description"),
  );
  add(data[0]);
  let { confirmation_id } = run(u, "preview_order");
  u.pending.expires = 0;
  assert.throws(() => run(u, "place_order", { confirmation_id }));
  let o = run(u, "place_order", {
    confirmation_id: run(u, "preview_order").confirmation_id,
  });
  for (let status of [
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
  ]) {
    o.created_at -= 30000;
    assert.equal(run(u, "track_order").status, status);
  }
});
test("signup login, edit, explicit yes", async () => {
  let creds = { ...p, email: "me@example.com", password: "some password" };
  let { token } = await api("signup", creds);
  await assert.rejects(api("login", { ...creds, password: "incorrect" }));
  let login = await api("login", creds);
  for (let message of ["dosa", "make it two"])
    await api("chat", { message }, token);
  let me = () => api("me", undefined, login.token);
  assert.equal((await me()).cart.items[0].quantity, 2);
  assert.equal((await me()).latest, null);
  await api("chat", { message: "yes" }, token);
  if (!(await me()).latest) await api("chat", { message: "yes" }, token);
  assert.equal((await me()).latest.status, "PLACED");
});
test("explicit spend cap survives edits and high value chat requires two yes turns", async () => {
  let api = await session(p);
  let say = (message) => api("chat", { message });
  await say("dosa under 400");
  await say("make it two");
  assert.ok((await api("me")).cart.total <= 400);
  await say("clear");
  await say("order 10 dosa");
  assert.ok((await api("me")).cart.total > 2000);
  await say("yes");
  assert.equal((await api("me")).latest, null);
  await say("yes");
  assert.equal((await api("me")).latest.status, "PLACED");
});
