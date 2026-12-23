export const base = process.env.TEST_BASE;
if (!base)
  throw Error("Use npm test or npm run browser from the repository root");

export async function api(path, body, token) {
  let r = await fetch(base + "/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + token,
    },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw Error(await r.text());
  return path === "chat"
    ? (await r.text())
        .trim()
        .split("\n")
        .map((x) => JSON.parse(x))
    : r.json();
}
export async function session(profile) {
  let { token } = await api("eval/token", profile);
  return (path, body) => api(path, body, token);
}
