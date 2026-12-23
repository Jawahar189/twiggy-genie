"""Opt-in concurrency test using an isolated private Blob document."""

from uuid import uuid4

from fastapi import HTTPException

from backend.app.blob_store import read, write


def main():
    path = "checks/" + uuid4().hex
    write(path, {"version": 1})
    data, tag = read(path)
    assert data == {"version": 1} and tag
    write(path, {"version": 2}, tag)
    try:
        write(path, {"version": 3}, tag)
    except HTTPException as e:
        assert e.status_code == 409
    else:
        raise AssertionError("Stale write accepted")
    assert read(path)[0] == {"version": 2}
    print("Conditional updates verified")


if __name__ == "__main__":
    main()
