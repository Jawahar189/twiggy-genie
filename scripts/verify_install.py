"""Check runtime imports without opening the user's database."""

import os

os.environ["DB_PATH"] = ":memory:"
from backend.app.database import seed
from backend.app.main import app

if __name__ == "__main__":
    seed()
    assert app.title == "Twiggy"
