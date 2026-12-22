"""Load the official dataset exactly as supplied. Idempotent: run it as often as you like.

    python -m backend.app.services.dataset_import
"""
import json
import logging
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.config import ROOT
from backend.app.database.session import session_scope
from backend.app.models import Dish, Restaurant

log = logging.getLogger("twiggy.import")
DATASET_DIR = ROOT / "dataset"


def _load(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}. Place the official dataset files in {DATASET_DIR}; "
                                "this project never generates substitute data.")
    return json.loads(path.read_text(encoding="utf-8"))


def _upsert(db: Session, model, rows: list[dict]) -> None:
    for start in range(0, len(rows), 500):
        stmt = insert(model).values(rows[start:start + 500])
        updates = {c: stmt.excluded[c] for c in rows[0] if c != "id"}
        db.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=updates))


def import_dataset(db: Session, directory: Path = DATASET_DIR) -> tuple[int, int]:
    restaurants = _load(directory / "restaurants.json")
    dishes = _load(directory / "dishes.json")
    _upsert(db, Restaurant, restaurants)
    _upsert(db, Dish, [{**d, "allergens": d.get("allergens")} for d in dishes])
    return len(restaurants), len(dishes)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    with session_scope() as session:
        log.info("Imported %d restaurants and %d dishes", *import_dataset(session))
