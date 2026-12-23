"""Private Vercel Blob documents. Compare-and-swap prevents lost cart updates."""

import json
import os
import secrets
from contextlib import contextmanager

import httpx
from fastapi import HTTPException

from .database import digest

store_id = os.environ["TWIGGY_STORE_ID"].removeprefix("store_").lower()
origin = f"https://{store_id}.private.blob.vercel-storage.com"
client = httpx.Client(
    headers={"Authorization": "Bearer " + os.environ["BLOB_READ_WRITE_TOKEN"]},
    timeout=10,
)


def read(path):
    # Private Blob's useCache=false option. Ordinary query parameters still hit the CDN.
    response = client.get(f"{origin}/{path}.json", params={"cache": "0"})
    if response.status_code == 404:
        return None, None
    response.raise_for_status()
    return response.json(), response.headers["etag"]


def write(path, document, etag=None):
    headers = {
        "x-api-version": "12",
        "x-vercel-blob-access": "private",
        "x-add-random-suffix": "0",
        "x-content-type": "application/json",
        "x-cache-control-max-age": "60",
        "x-allow-overwrite": "1" if etag else "0",
    }
    if etag:
        headers["x-if-match"] = etag
    response = client.put(
        "https://vercel.com/api/blob",
        params={"pathname": path + ".json"},
        headers=headers,
        content=json.dumps(document).encode(),
    )
    if response.status_code in (409, 412) or (
        response.status_code == 400 and "already exists" in response.text.lower()
    ):
        if not etag:
            raise FileExistsError(path)
        raise HTTPException(
            409, "Cart changed in another request. Please review it again."
        )
    response.raise_for_status()


def create_user(email, salt, key, state):
    uid = digest(email) if email else secrets.token_hex(32)
    write(
        "users/" + uid,
        {"salt": salt, "password": key.hex() if key else None, "state": state},
    )
    return uid


def find_user(email):
    uid = digest(email)
    data, _ = read("users/" + uid)
    if data:
        return {
            "id": uid,
            "salt": data["salt"],
            "password": bytes.fromhex(data["password"]),
        }


def save_session(token_hash, uid, expires):
    write("sessions/" + token_hash, {"uid": uid, "expires": expires})


def find_session(token_hash, now):
    data, _ = read("sessions/" + token_hash)
    if data and data["expires"] > now:
        return data["uid"]


@contextmanager
def locked_user(uid):
    path = "users/" + uid
    document, etag = read(path)
    if not document or not etag:
        raise HTTPException(503, "Account data unavailable")
    state = json.loads(document["state"])
    yield state
    after = json.dumps(state)
    if after != document["state"]:
        document["state"] = after
        write(path, document, etag)
