import { z } from "zod";
import { randomUUID } from "node:crypto";
import raw from "./data/twiggy_genie_v1/restaurants.json" with { type: "json" };
import dishes from "./data/twiggy_genie_v1/dishes.json" with { type: "json" };
const restaurants = raw.map(({ description, ...r }) => r);
const centers = {
  Bengaluru: [12.9716, 77.5946],
  Mumbai: [19.076, 72.8777],
  Delhi: [28.6139, 77.209],
  Hyderabad: [17.385, 78.4867],
  Chennai: [13.0827, 80.2707],
  Pune: [18.5204, 73.8567],
};
const str = z.string().trim().min(1).max(120),
  num = z.number().nonnegative(),
  int = num.int(),
  diet = z.enum(["veg", "jain", "eggetarian", "nonveg"]);
export const profile = z
  .object({
    city: z.enum(Object.keys(centers)),
    diet,
    allergens: z.array(str).max(30).default([]),
    budget: int.default(500),
    address: str.optional(),
    lat: z.number().min(-90).max(90).optional(),
    lng: z.number().min(-180).max(180).optional(),
  })
  .refine((p) => (p.lat == null) === (p.lng == null));
const aliases = {
  peanut: ["peanut", "groundnut", "moongphali"],
  tree_nut: ["tree nut", "cashew", "almond", "walnut", "pistachio"],
  egg: ["egg"],
  dairy: ["dairy", "milk", "paneer", "cheese", "butter", "ghee"],
  soy: ["soy", "soya", "soybean", "tofu"],
  shellfish: ["shellfish", "shrimp", "prawn", "crab", "lobster"],
  gluten: ["gluten", "wheat"],
};
export function normalize(words) {
  return [
    ...new Set(
      words.flatMap((w) => {
        let s = w.toLowerCase().replace(/[_-]/g, " ").trim().replace(/s$/, "");
        if (s === "nut") return ["peanut", "tree_nut"];
        return Object.keys(aliases).find((k) => aliases[k].includes(s)) || s;
      }),
    ),
  ];
}
function safe(d, p) {
  let a = normalize(p.allergens);
  return (
    (p.diet === "nonveg" ||
      (d.veg_type === "veg" && (p.diet !== "jain" || d.jain_friendly)) ||
      (p.diet === "eggetarian" && d.veg_type === "egg")) &&
    !a.some(
      (k) =>
        d.allergens.includes(k) ||
        !Object.hasOwn(aliases, k) ||
        aliases[k].some((w) => d.name.toLowerCase().includes(w)),
    )
  );
}
const dish = z.object({
  id: str,
  name: str,
  restaurant_id: str,
  veg_type: str,
  jain_friendly: z.boolean(),
  spice_level: int,
  allergens: z.array(str),
  price: int,
  prep_minutes: int,
  rating: num,
  eta_minutes: int,
});
const restaurant = z.object({
  id: str,
  name: str,
  cuisine: str,
  city: str,
  rating: num,
  is_open: z.boolean(),
  eta_minutes: int,
  min_price: int,
});
const line = dish.extend({ quantity: int }),
  cart = z.object({
    items: z.array(line),
    total: int,
    eta_minutes: int,
    over_budget: z.boolean(),
  });
const order = cart.extend({ order_id: str, status: str, created_at: num });
const filters = {
  query: str.optional(),
  cuisine: str.optional(),
  veg: z.boolean().optional(),
  diet: diet.optional(),
  max_price: num.optional(),
  min_rating: num.optional(),
  max_eta: int.optional(),
  min_spice: int.optional(),
  max_spice: int.optional(),
  exclude_allergens: z.array(str).optional(),
  restaurant_id: str.optional(),
};
const spec = (description, input, output) => ({
  description,
  input: z.strictObject(input),
  output,
});
export const tools = {
  search_restaurants: spec(
    "Open restaurants in your city. Query matches dish or restaurant name. Price and ETA (minutes) apply per dish, rating to restaurant.",
    filters,
    z.object({ restaurants: z.array(restaurant), matches: z.array(dish) }),
  ),
  get_menu: spec(
    "Available profile-compatible dishes with travel included in ETA.",
    { ...filters, restaurant_id: str },
    z.object({ dishes: z.array(dish) }),
  ),
  add_to_cart: spec(
    "Add quantity, or set absolute quantity (0 removes). Optional replace_dish_id swaps a line.",
    {
      dish_id: str,
      quantity: int.max(100).default(1),
      set: z.boolean().optional(),
      replace_dish_id: str.optional(),
    },
    cart,
  ),
  view_cart: spec("See current items and total INR.", {}, cart),
  preview_order: spec(
    "Preview and show total to user. Confirmation expires in five minutes.",
    {},
    cart.extend({
      confirmation_id: str,
      expires_at: num,
      requires_extra_confirmation: z.boolean(),
    }),
  ),
  place_order: spec(
    "Only after explicit user consent. If extra confirmation required, ask again and use new ID.",
    { confirmation_id: str },
    order.partial().extend({
      total: int,
      requires_extra_confirmation: z.boolean().optional(),
      confirmation_id: str.optional(),
    }),
  ),
  track_order: spec(
    "Check status by ID or latest order.",
    { order_id: str.optional() },
    order,
  ),
  cancel_order: spec(
    "Cancel before preparation.",
    { order_id: str.optional() },
    order,
  ),
};
function check(ok, msg) {
  if (!ok) throw Error(msg);
}
export function run(u, name, input = {}) {
  let t = Object.hasOwn(tools, name) && tools[name];
  check(t, "Unknown tool");
  let f = t.input.parse(input),
    p = u.profile,
    now = Date.now();
  let [lat, lng] = p.lat == null ? centers[p.city] : [p.lat, p.lng];
  const nearby = restaurants.filter((r) => r.city === p.city && r.is_open);
  function enrich(d, r) {
    let km =
      111.195 *
      Math.hypot(
        lat - r.lat,
        (lng - r.lng) * Math.cos(((lat + r.lat) * Math.PI) / 360),
      );
    return { ...d, eta_minutes: d.prep_minutes + Math.ceil(km * 3) };
  }
  function lookup(id) {
    let d = dishes.find((x) => x.id === id),
      r = nearby.find((x) => x.id === d?.restaurant_id);
    check(r, "Unknown dish, closed restaurant or outside delivery city");
    check(safe(d, p), "Blocked by diet or allergens");
    return enrich(d, r);
  }
  function view(lines = u.cart) {
    let items = lines.map((x) => ({
      ...lookup(x.dish_id),
      quantity: x.quantity,
    }));
    let total = items.reduce((s, x) => s + x.quantity * x.price, 0);
    return {
      items,
      total,
      eta_minutes: Math.max(0, ...items.map((x) => x.eta_minutes)),
      over_budget: total > p.budget,
    };
  }
  if (name === "search_restaurants" || name === "get_menu") {
    let results = [],
      matches = [];
    for (let r of nearby) {
      if (
        (f.restaurant_id && r.id !== f.restaurant_id) ||
        r.rating < (f.min_rating ?? 0) ||
        !r.cuisine.toLowerCase().includes(f.cuisine?.toLowerCase() || "")
      )
        continue;
      let list = dishes
        .filter(
          (d) =>
            d.restaurant_id === r.id &&
            safe(d, p) &&
            safe(d, {
              diet: f.diet || "nonveg",
              allergens: f.exclude_allergens || [],
            }) &&
            (!f.veg || d.veg_type === "veg") &&
            d.price <= (f.max_price ?? Infinity) &&
            d.spice_level >= (f.min_spice ?? 0) &&
            d.spice_level <= (f.max_spice ?? 5) &&
            (d.name + " " + r.name)
              .toLowerCase()
              .includes(f.query?.toLowerCase() || ""),
        )
        .map((d) => enrich(d, r))
        .filter((d) => d.eta_minutes <= (f.max_eta ?? Infinity));
      if (list.length) {
        results.push({
          ...r,
          min_price: Math.min(...list.map((d) => d.price)),
          eta_minutes: Math.min(...list.map((d) => d.eta_minutes)),
        });
        matches.push(...list);
      }
    }
    matches.sort(
      (a, b) => b.rating - a.rating || a.eta_minutes - b.eta_minutes,
    );
    return name === "get_menu"
      ? { dishes: matches }
      : { restaurants: results, matches: matches.slice(0, 40) };
  }
  if (name === "add_to_cart") {
    let d = lookup(f.dish_id),
      lines = u.cart.filter((x) => x.dish_id !== f.replace_dish_id);
    if (f.replace_dish_id)
      check(lines.length < u.cart.length, "Missing swap item");
    let old = lines.find((x) => x.dish_id === d.id);
    let quantity = f.quantity + (f.set ? 0 : old?.quantity || 0);
    check(quantity <= 100, "Quantity limit exceeded");
    lines = lines.filter((x) => x !== old);
    if (quantity) lines.push({ dish_id: d.id, quantity });
    let result = view(lines);
    check(
      new Set(result.items.map((x) => x.restaurant_id)).size <= 1,
      "Choose dishes from one restaurant",
    );
    u.cart = lines;
    u.pending = null;
    u.chatId = null;
    return result;
  }
  if (name === "view_cart") return view();
  if (name === "preview_order") {
    let c = view();
    check(c.total, "Cart is empty");
    let extra = c.total > 2000 || c.over_budget;
    u.pending = { id: randomUUID(), expires: now + 300000, extra };
    return {
      ...c,
      confirmation_id: u.pending.id,
      expires_at: u.pending.expires,
      requires_extra_confirmation: extra,
    };
  }
  if (name === "place_order") {
    let a = u.pending;
    check(
      a && a.id === f.confirmation_id && a.expires > now,
      "Invalid or expired confirmation. Preview again.",
    );
    let c = view();
    if (a.extra) {
      a.extra = false;
      a.id = randomUUID();
      return {
        requires_extra_confirmation: true,
        confirmation_id: a.id,
        total: c.total,
      };
    }
    let o = { ...c, order_id: randomUUID(), created_at: now, status: "PLACED" };
    u.orders.unshift(o);
    u.cart = [];
    u.pending = null;
    u.chatId = null;
    return o;
  }
  let o = f.order_id
    ? u.orders.find((o) => o.order_id === f.order_id)
    : u.orders[0];
  check(o, "Order not found");
  if (o.status !== "CANCELLED")
    o.status = [
      "PLACED",
      "ACCEPTED",
      "PREPARING",
      "OUT_FOR_DELIVERY",
      "DELIVERED",
    ][Math.min(4, Math.floor((now - o.created_at) / 30000))];
  if (name === "cancel_order") {
    check(
      ["PLACED", "ACCEPTED"].includes(o.status),
      "Cancellation window closed",
    );
    o.status = "CANCELLED";
  }
  return o;
}
