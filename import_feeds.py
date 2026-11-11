"""
import_feeds.py — import starého feeds.py do tabulky sources v PostgreSQL.
"""

import asyncio
import os
import sys
from pathlib import Path
import json

import asyncpg

# Import starého feeds.py (musí být ve stejné složce)
sys.path.insert(0, str(Path(__file__).parent))
try:
    from feeds import RSS_FEEDS
except ImportError:
    print("Chyba: feeds.py nenalezen. Ujisti se, že je ve stejné složce.")
    sys.exit(1)

async def import_feeds():
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("Chybí DATABASE_URL")
        sys.exit(1)

    conn = await asyncpg.connect(dsn)
    
    inserted = 0
    skipped = 0
    
    for name, config in RSS_FEEDS.items():
        try:
            # Zjistíme, jestli už zdroj neexistuje
            existing = await conn.fetchrow(
                "SELECT id FROM sources WHERE name = $1", name
            )
            if existing:
                print(f"[SKIP] {name} už existuje")
                skipped += 1
                continue

            # Připravíme JSON pro allow (pokud existuje)
            allow_json = None
            if config.get("allow"):
                allow_json = json.dumps(config["allow"], ensure_ascii=False)

            # Vložíme nový zdroj
            await conn.execute(
                """
                INSERT INTO sources 
                (name, domain, base_url, language, type, is_active, 
                 feed_xml, json_config, template, allow, user_id)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                """,
                name,
                name,  # domain = name (např. novinky.cz)
                config.get("url"),  # base_url
                "cs-CZ",  # language (můžeš změnit)
                config.get("type", "news"),  # type (news/shop/blog)
                config.get("enabled", True),  # is_active
                config.get("url"),  # feed_xml
                None,  # json_config
                config.get("template", "standard"),  # template
                allow_json,  # allow (jako JSON string)
                1,  # user_id (admin)
            )
            print(f"[OK] {name} vložen")
            inserted += 1
            
        except Exception as e:
            print(f"[ERR] {name}: {e}")
    
    await conn.close()
    print(f"\n[DONE] Vloženo: {inserted}, přeskočeno: {skipped}")

if __name__ == "__main__":
    asyncio.run(import_feeds())