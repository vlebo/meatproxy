from typing import Any

from sqlalchemy.orm import Session

from app.core.catalog import DEFAULT_SETTINGS
from app.models import SiteSetting


def get_all(db: Session) -> dict[str, Any]:
    out = dict(DEFAULT_SETTINGS)
    for row in db.query(SiteSetting).all():
        if row.key in out:
            out[row.key] = row.value
    return out


def get(db: Session, key: str) -> Any:
    row = db.get(SiteSetting, key)
    return row.value if row is not None else DEFAULT_SETTINGS[key]


def set_many(db: Session, values: dict[str, Any]) -> None:
    for key, value in values.items():
        if key not in DEFAULT_SETTINGS:
            raise KeyError(key)
        row = db.get(SiteSetting, key)
        if row is None:
            db.add(SiteSetting(key=key, value=value))
        else:
            row.value = value
