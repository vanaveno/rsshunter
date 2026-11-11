"""
enrich_worker.py — Pomalý worker, který doplňuje HTML content pro články bez něj.
Běží nonstop a každých 30 sekund zpracuje 1 článek.
"""

import asyncio
import os
import sys
import random

import asyncpg
import httpx
import trafilatura
from bs4 import BeautifulSoup

async def process_one(conn):
    # Najdeme 1 článek bez contentu
    row = await conn.fetchrow(
        """
        SELECT id, link FROM posts
        WHERE (content IS NULL OR content = '' OR LENGTH(content) < 200)
          AND link IS NOT NULL
        LIMIT 1
        """
    )
    if not row:
        return False  # Žádný článek k doplnění
    
    post_id = row["id"]
    url = row["link"]
    
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                return True  # Zkusíme další
        
        extracted = trafilatura.extract(
            resp.text,
            with_metadata=False,
            include_comments=False,
            include_tables=True,
        )
        metadata = trafilatura.extract_metadata(resp.text)
        meta_description = getattr(metadata, "description", None) if metadata else None
        image_url = getattr(metadata, "image", None) if metadata else None
        
        soup = BeautifulSoup(resp.text, "html.parser")
        meta_keywords = None
        kw = soup.find("meta", attrs={"name": "keywords"})
        if kw and kw.get("content"):
            meta_keywords = kw["content"]
        
        if not image_url:
            og_img = soup.find("meta", attrs={"property": "og:image"})
            if og_img and og_img.get("content"):
                image_url = og_img["content"]
        
        await conn.execute(
            """
            UPDATE posts
            SET content = COALESCE($1, content),
                content_source = 'html',
                meta_description = COALESCE($2, meta_description),
                meta_keywords = COALESCE($3, meta_keywords),
                image_url = COALESCE($4, image_url),
                fetched_at = NOW()
            WHERE id = $5
            """,
            extracted, meta_description, meta_keywords, image_url, post_id,
        )
        print(f"[OK] {post_id}")
        return True
        
    except Exception as e:
        print(f"[ERR] {post_id}: {e}")
        return True  # Zkusíme další

async def main():
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("Chybí DATABASE_URL")
        sys.exit(1)
    
    conn = await asyncpg.connect(dsn)
    
    while True:
        has_more = await process_one(conn)
        if not has_more:
            print("Vše doplněno. Čekám 10 minut...")
            await asyncio.sleep(600)  # Počkej 10 minut a zkus znovu
        else:
            # Náhodná pauza 20-40 sekund (šetrné)
            delay = random.uniform(20, 40)
            await asyncio.sleep(delay)
    
    await conn.close()

if __name__ == "__main__":
    asyncio.run(main())