const $ = (id) => document.getElementById(id),
  account = $("account"),
  feed = $("feed");
let token = sessionStorage.token,
  busy = false,
  previous = "",
  timer;
async function api(url, body) {
  let r = await fetch("/api/" + url, {
    method: body ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw Error((await r.json()).error);
  return url === "chat"
    ? r.body.pipeThrough(new TextDecoderStream())
    : r.json();
}
function bubble(text, kind = "") {
  let p = document.createElement("p");
  p.className = kind;
  p.textContent = text;
  feed.append(p);
  feed.scrollTop = feed.scrollHeight;
  return p;
}
async function update() {
  let { profile: p, cart: c, latest: o } = await api("me");
  $("who").textContent = p.city + " · " + p.diet + " · ₹" + p.budget;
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
  $("status").textContent = o
    ? o.status.replaceAll("_", " ") + " · ₹" + o.total
    : "No orders yet";
  $("cancel").hidden = !["PLACED", "ACCEPTED"].includes(o?.status);
  if (o && previous && previous !== o.status)
    bubble("Order update · " + $("status").textContent);
  previous = o?.status || "";
}
async function open() {
  await update();
  $("welcome").hidden = true;
  $("desk").hidden = $("out").hidden = false;
  bubble("What would you like to eat? Try “a spicy dosa under ₹400”.");
  watch();
}
async function watch() {
  try {
    let r = await fetch("/api/events", {
      headers: { Authorization: "Bearer " + token },
    });
    if (!r.ok) return;
    for await (let chunk of r.body) if (!busy) await update();
  } catch {}
  timer = setTimeout(watch, 5000);
}
$("out").onclick = () => {
  sessionStorage.removeItem("token");
  location.reload();
};
$("mode").onclick = () => {
  let login = ($("info").disabled = !$("info").disabled);
  $("info").hidden = login;
  account.querySelector("h2").textContent = login
    ? "Welcome back"
    : "Create your profile";
  $("mode").textContent = login
    ? "Create an account"
    : "Already registered? Sign in";
};
account.onsubmit = async (e) => {
  e.preventDefault();
  let b = Object.fromEntries(new FormData(account));
  if (b.city) {
    b.budget = +b.budget;
    b.allergens = b.allergens
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    for (let k of ["lat", "lng"])
      if (b[k]) b[k] = +b[k];
      else delete b[k];
  }
  try {
    token = sessionStorage.token = (
      await api(b.city ? "signup" : "login", b)
    ).token;
    await open();
  } catch (err) {
    account.querySelector("output").textContent = err.message;
  }
};
async function send(message) {
  if (busy || !message.trim()) return;
  busy = true;
  bubble(message, "you");
  $("compose").reset();
  try {
    let buf = "",
      answer;
    for await (let part of await api("chat", { message })) {
      let lines = (buf + part).split("\n");
      buf = lines.pop();
      for (let l of lines) {
        let x = JSON.parse(l);
        if (x.tool)
          bubble(
            "↳ " +
              x.tool.replaceAll("_", " ") +
              "  " +
              Object.values(x.args).filter(Boolean).join(" "),
            "trace",
          );
        else {
          answer ??= bubble("");
          answer.textContent += x.delta;
          feed.scrollTop = feed.scrollHeight;
        }
      }
    }
    await update();
    if ($("voice").checked && window.speechSynthesis)
      speechSynthesis.speak(new SpeechSynthesisUtterance(answer.textContent));
  } catch (e) {
    bubble(e.message);
  } finally {
    busy = false;
  }
}
$("compose").onsubmit = (e) => {
  e.preventDefault();
  send(e.target.elements.message.value);
};
for (let b of document.querySelectorAll("#ideas button,aside button"))
  b.onclick = () => send(b.textContent);
const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
$("mic").hidden = !Speech;
$("mic").onclick = () => {
  let r = new Speech();
  r.lang = "en-IN";
  r.onresult = (e) => {
    $("compose").elements.message.value = e.results[0][0].transcript;
  };
  r.start();
};
if (token) open().catch(() => sessionStorage.removeItem("token"));
