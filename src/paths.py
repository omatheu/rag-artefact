from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
PROCESSED = DATA / "processed"
DATABASE = PROCESSED / "store.sqlite3"
POLICIES = PROCESSED / "policies.md"
INDEX = PROCESSED / "search.npz"
