"""
detect_lang.py — Detekce jazyka z textu pro články, které ho nemají.

Použití:
    DATABASE_URL=... python3 detect_lang.py
    DATABASE_URL=... python3 detect_lang.py --all  # přepočítá i existující
"""

import asyncio
import os
import sys

import asyncpg

try:
    from langdetect import detect, DetectorFactory
    DetectorFactory.seed = 0  # deterministické výsledky
except ImportError:
    print("Chybí langdetect. Nainstaluj: pip install langdetect")
    sys.exit(1)


# Normalizace jazyků (starý → nový)
LANG_NORMALIZE = {
    "cz": "cs",
}


async def detect_for_post(post_id: str, title: str, summary: str, content: str):
    """Detekuje jazyk z textu."""
    # Kombinujeme title + summary + content (content je nejspolehlivější)
    text = f"{title or ''} {summary or ''} {content or ''}".strip()
    if len(text) < 20:
        return None  # příliš krátké

    try:
        lang = detect(text[:500])  # prvních 500 znaků stačí
        lang = lang.lower()
        # Normalizace
        lang = LANG_NORMALIZE.get(lang, lang)
        return lang[:2]
    except Exception as e:
        print(f"[ERR] {post_id}: {e}")
        return None


async def main():
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("Chybí DATABASE_URL")
        sys.exit(1)

    # Argumenty
    recalc_all = "--all" in sys.argv

    conn = await asyncpg.connect(dsn)

    # Načteme články, které potřebují detekci
    if recalc_all:
        query = "SELECT id, title, summary, content, lang FROM posts"
        print("[INFO] Přepočítávám jazyk pro VŠECHNY články")
    else:
        query = """
            SELECT id, title, summary, content, lang FROM posts
            WHERE lang IS NULL OR lang = ''
        """
        print("[INFO] Detekuji jazyk pro články s lang IS NULL nebo prázdný")

    rows = await conn.fetch(query)
    total = len(rows)
    print(f"[INFO] Nalezeno {total} článků")

    updated = 0
    skipped = 0

    for i, row in enumerate(rows, 1):
        lang = await detect_for_post(
            row["id"], row["title"], row["summary"], row["content"]
        )
        if lang:
            await conn.execute(
                "UPDATE posts SET lang = $1 WHERE id = $2",
                lang, row["id"],
            )
            updated += 1
        else:
            skipped += 1

        if i % 100 == 0:
            print(f"[PROGRESS] {i}/{total} (updated: {updated}, skipped: {skipped})")

    await conn.close()
    print(f"[DONE] Updated: {updated}, Skipped: {skipped}")


if __name__ == "__main__":
    asyncio.run(main())