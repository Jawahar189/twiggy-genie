export async function api(url, body) {
  let r = await fetch("/api/" + url, {
    method: body ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + sessionStorage.token,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw Error((await r.json()).error);
  return url === "chat"
    ? r.body.pipeThrough(new TextDecoderStream())
    : r.json();
}
