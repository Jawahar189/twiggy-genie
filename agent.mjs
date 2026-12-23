import { run, normalize } from "./commerce.mjs";
import dishes from "./data/twiggy_genie_v1/dishes.json" with { type: "json" };
const names = [
  ...new Set(dishes.map((d) => d.name.split(" (")[0].toLowerCase())),
].sort((a, b) => b.length - a.length);
export function chat(u, text, emit) {
  function call(tool, args = {}) {
    emit({ tool, args: tool === "place_order" ? {} : args });
    return run(u, tool, args);
  }
  let s = text
    .trim()
    .toLowerCase()
    .replace(/[.!?]+$/, "")
    .replace(/\bbiryanis\b/g, "biryani")
    .replace(/\bteekha\b/g, "spicy")
    .replace(/\bdo plate\b/g, "two");
  let id = u.chatId;
  u.chatId = null;
  function preview() {
    let c = call("preview_order");
    u.chatId = c.confirmation_id;
    return (
      c.items
        .map((x) => x.quantity + " × " + x.name + " (₹" + x.price + " each)")
        .join(", ") +
      " • ₹" +
      c.total +
      " • " +
      c.eta_minutes +
      " min. " +
      (c.requires_extra_confirmation
        ? "Above budget or ₹2,000. Two approvals required. "
        : "") +
      "Reply yes to confirm."
    );
  }
  if (/^(yes|haan|yes please|yes confirm)$/.test(s)) {
    if (!id) return "No active preview. Would you like to review your cart?";
    let o = call("place_order", { confirmation_id: id });
    if (o.requires_extra_confirmation) {
      u.chatId = o.confirmation_id;
      return (
        "Please confirm again for ₹" +
        o.total +
        ". Reply yes to place the order."
      );
    }
    u.filters = null;
    return "Placed • " + o.order_id + " • ₹" + o.total;
  }
  if (/^(no|stop|nahi)$/.test(s)) {
    u.pending = null;
    return "Stopped. Your cart is unchanged.";
  }
  if (/^(track|status|cancel)/.test(s))
    return call(s.startsWith("cancel") ? "cancel_order" : "track_order").status;
  let c = call("view_cart"),
    last = c.items.at(-1);
  if (/^(clear|empty)/.test(s)) {
    for (let d of c.items)
      call("add_to_cart", { dish_id: d.id, set: true, quantity: 0 });
    u.filters = null;
    return "Cart cleared.";
  }
  if (/^(cart|checkout|preview|review|show cart)/.test(s)) return preview();
  if (/usual|order again/.test(s)) {
    let o = u.orders.find((x) => x.status !== "CANCELLED");
    if (!o || last)
      return "I need a past order and an empty cart. What would you like?";
    for (let x of o.items)
      call("add_to_cart", { dish_id: x.id, quantity: x.quantity });
    return preview();
  }
  let qty = Number(
    s.match(/(?:^|order |for |make it |add |get me )(\d+)\b(?!\s*min)/)?.[1] ||
      1,
  );
  if (/\btwo\b/.test(s)) qty = 2;
  if (qty < 1 || qty > 100)
    return "How many portions would you like, between 1 and 100?";
  if (/make it (two|\d+|one)|^remove/.test(s)) {
    if (!last) return "Which dish should I change?";
    if (
      !s.startsWith("remove") &&
      u.filters?.cap != null &&
      c.total + last.price * (qty - last.quantity) > u.filters.cap
    )
      return "That would exceed your stated total. What budget should I use?";
    let x = call("add_to_cart", {
      dish_id: last.id,
      set: true,
      quantity: s.startsWith("remove") ? 0 : qty,
    });
    return x.items.length ? preview() : "Cart cleared.";
  }
  let swap = /swap|replace|less spicy|milder/.test(s);
  if (swap && !last) return "Which dish should I replace?";
  let old = swap
    ? c.items.find((x) => s.includes(x.name.split(" ")[0].toLowerCase())) ||
      last
    : null;
  if (old) qty = old.quantity;
  let f = { ...u.filters };
  let amount = s.match(/(?:under|below|within|budget|up to)\s*₹?\s*(\d+)/);
  if (amount) f.cap = Number(amount[1]);
  let time = s.match(/(\d+)\s*min/);
  if (time) f.max_eta = +time[1];
  if (/jain/.test(s)) f.diet = "jain";
  else if (/\bveg(etarian)?\b/.test(s) && !/non[- ]?veg/.test(s)) f.veg = true;
  let avoid = [
    ...s.matchAll(
      /(?:no |without |allergic to |avoid )([\w-]+(?: nuts?)?)|(\w+)[ -]free/g,
    ),
  ].map((m) => m[1] || m[2]);
  f.exclude_allergens = normalize([...(f.exclude_allergens || []), ...avoid]);
  if (/less spicy|mild|not spicy/.test(s)) {
    delete f.min_spice;
    f.max_spice = old ? old.spice_level - 1 : 2;
  } else if (/spicy/.test(s)) {
    delete f.max_spice;
    f.min_spice = 4;
  }
  let cuisine = s.match(
    /south indian|north indian|chinese|dessert|healthy|street food|seafood/,
  )?.[0];
  let query =
    s.match(/from ([\w ]+ \d+)/)?.[1] ||
    names.find((n) => s.includes(n)) ||
    s.match(
      /chicken biryani|prawn curry|egg fried rice|paneer biryani|biryani|paneer|dosa|idli|chicken|pizza|rice|noodles|salad|prawn|mutton|burger|dal|fish|egg/,
    )?.[0];
  if (old && /less spicy|milder/.test(s)) query = undefined;
  if (
    !query &&
    !cuisine &&
    !swap &&
    !amount &&
    !time &&
    !/spicy|mild|lunch|dinner|breakfast|jain|vegetarian|recommend/.test(s)
  ) {
    u.filters = f;
    return "What dish or cuisine would you like?";
  }
  let { cap, ...filters } = f;
  let remaining = c.items.filter((x) => x !== old);
  if (remaining.length) filters.restaurant_id = remaining[0].restaurant_id;
  if (cap == null && qty === 1 && !old)
    filters.max_price = Math.max(0, u.profile.budget - c.total);
  if (cap != null)
    filters.max_price = Math.max(
      0,
      (cap - remaining.reduce((a, x) => a + x.price * x.quantity, 0)) / qty,
    );
  let { matches } = call("search_restaurants", { ...filters, cuisine, query });
  let d = matches.find((x) => x.id !== old?.id);
  if (!d)
    return (
      "No safe open match in " +
      u.profile.city +
      " for those constraints. Would you like a different dish?"
    );
  call("add_to_cart", {
    dish_id: d.id,
    quantity: qty,
    replace_dish_id: old?.id,
  });
  u.filters = f;
  return preview();
}
