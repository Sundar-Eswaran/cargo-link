from sqlalchemy import text
from sqlalchemy.orm import Session


def next_prefixed_id(db: Session, table: str, id_col: str, prefix: str, width: int) -> str:
    """Portable sequential ID generator for both PostgreSQL and SQLite."""
    rows = db.execute(
        text(f"SELECT {id_col} FROM {table} WHERE {id_col} LIKE :pat"),
        {"pat": f"{prefix}%"},
    ).fetchall()
    max_num = 0
    plen = len(prefix)
    for (val,) in rows:
        if not val or not val.startswith(prefix):
            continue
        suffix = val[plen:]
        if suffix.isdigit():
            num = int(suffix)
            if num > max_num:
                max_num = num
    return f"{prefix}{max_num + 1:0{width}d}"
