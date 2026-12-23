export function renderCart(c, p) {
  const $ = (id) => document.getElementById(id);
  $("lines").replaceChildren();
  if (!c.items.length) $("lines").textContent = "Your cart is empty.";
  for (let d of c.items) {
    let row = document.createElement("p");
    row.textContent =
      d.quantity + " × " + d.name + " · ₹" + d.quantity * d.price;
    $("lines").append(row);
  }
  $("total").textContent = "₹" + c.total;
  $("eta").textContent = c.items.length
    ? c.eta_minutes +
      " min · " +
      (p.address || p.city) +
      (c.over_budget ? " · Over budget" : "")
    : "";
}
