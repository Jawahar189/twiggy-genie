"""Check the pinned Python dependencies before launching the Windows menu."""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

if __name__ == "__main__":
    for pin in Path("backend/requirements.txt").read_text().splitlines():
        name, expected = pin.split("==")
        try:
            if version(name) != expected:
                raise SystemExit(1)
        except PackageNotFoundError:
            raise SystemExit(1) from None
