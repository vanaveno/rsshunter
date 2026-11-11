"""
import_posts.py — Import starých dat ze Zero (SQLite articles) do PostgreSQL na N.

Použití:
    DATABASE_URL=... python3 import_posts.py articles_export.json
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import asyncpg


# Mapování Zero status → N status
ZERO_STATUS_MAP = {
    "pending": 0,
    "exported": 0,
    "processed": 1,
}


def parse_datetime(val):
    """Převede string na datetime objekt (nebo None)."""
    if not val:
        return None
    if isinstance(val, datetime):
        return val
    if isinstance(val, str):
        val = val.strip()
        if not val:
            return None
        # Zkus ISO 8601 (s timezone)
        try:
            return datetime.fromisoformat(val)
        except ValueError:
            pass
        # Zkus další formáty
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d",
        ):
            try:
                return datetime.strptime(val, fmt)
            except ValueError:
                continue
    return None


async def import_file(conn, path: Path, default_status: int = 0):
    if not path.exists():
        print(f"[SKIP] {path} neexistuje")
        return 0

    data = json.loads(path.read_text(encoding="utf-8"))
    if not data:
        print(f"[SKIP] {path} je prázdný")
        return 0

    if isinstance(data, dict):
        data = data.get("items", [])

    print(f"[INFO] Načteno {len(data)} článků z JSON")

    inserted = 0
    skipped = 0
    errors = 0

    for r in data:
        try:
            # Status: TEXT → INT
            zero_status = (r.get("status") or "pending").lower()
            status = ZERO_STATUS_MAP.get(zero_status, default_status)

            # Převeď časy na datetime
            published = parse_datetime(r.get("published"))
            fetched_at = parse_datetime(r.get("fetched_at"))

            result = await conn.execute(
                """INSERT INTO posts
                   (id, source, title, link, summary, content, author,
                    category_raw, lang, published, fetched_at, status)
                   VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                   ON CONFLICT (id) DO NOTHING""",
                r.get("id"),
                r.get("source"),
                r.get("title"),
                r.get("link"),
                r.get("summary"),
                r.get("content"),
                r.get("author"),
                r.get("category_raw"),
                r.get("lang"),
                published,
                fetched_at,
                status,
            )
            if result == "INSERT 0 1":
                inserted += 1
            else:
                skipped += 1
        except Exception as e:
            errors += 1
            if errors <= 10:
                print(f"[ERR] {r.get('id')}: {e}")

    print(f"[OK] {path.name}: {inserted} vloženo, {skipped} přeskočeno, {errors} chyb")
    return inserted


async def main():
    if len(sys.argv) < 2:
        print("Použití: DATABASE_URL=... python3 import_posts.py articles_export.json")
        sys.exit(1)

    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("Chybí DATABASE_URL")
        sys.exit(1)

    conn = await asyncpg.connect(dsn)
    total = await import_file(conn, Path(sys.argv[1]), default_status=0)
    await conn.close()
    print(f"[DONE] Celkem vloženo: {total}")


if __name__ == "__main__":
    asyncio.run(main())