"""
enrich_html.py — Doplnění HTML obsahu pro články, které nemají content.
Spouštět na N (uvnitř kontejneru).
"""

import asyncio
import os
import sys
import random

import asyncpg
import httpx
import trafilatura
from bs4 import BeautifulSoup

# Zkusíme curl_cffi (pro obejití 403)
try:
    from curl_cffi.requests import AsyncSession as CurlSession
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False
    print("[WARN] curl_cffi není nainstalován. 403 chyby nebudou obejity.")


def clean_keywords(keywords: str) -> str:
    if not keywords:
        return None
    parts = [k.strip() for k in keywords.split(",") if k.strip()]
    seen = set()
    unique = []
    for k in parts:
        if k.lower() not in seen:
            seen.add(k.lower())
            unique.append(k)
    return ", ".join(unique)


def clean_text(text: str) -> str:
    if not text:
        return text
    text = text.replace("--M", "").replace("--More--", "").replace("--", "")
    return text.strip()


async def fetch_html(url: str) -> dict:
    """Stáhne HTML a vytáhne content. Zkusí curl_cffi při 403."""
    if not url or not url.startswith("http") or url.count("http") > 1:
        return {"status": "invalid"}

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    html = None
    status = None

    # 1) Normální httpx
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
            resp = await client.get(url, headers=headers)
            status = resp.status_code
            if resp.status_code == 200:
                html = resp.text
    except Exception as e:
        print(f"[HTML ERR] {url}: {e}")

    # 2) Pokud 403 a máme curl_cffi
    if status == 403 and CURL_CFFI_AVAILABLE:
        print(f"[HTML RETRY] {url} → 403, zkouším curl_cffi...")
        try:
            async with CurlSession(impersonate="chrome120") as curl_session:
                resp = await curl_session.get(url, timeout=30)
                if resp.status_code == 200:
                    html = resp.text
                    print(f"[HTML OK] {url} → 200 (curl_cffi)")
                else:
                    print(f"[HTML ERR] {url} → HTTP {resp.status_code} (i curl_cffi)")
        except Exception as e:
            print(f"[HTML ERR] curl_cffi {url}: {e}")

    if not html:
        return {"status": f"http_{status}" if status else "error"}

    # Extrakce
    extracted = trafilatura.extract(html, with_metadata=False, include_comments=False, include_tables=True)
    metadata = trafilatura.extract_metadata(html)
    meta_description = getattr(metadata, "description", None) if metadata else None
    image_url = getattr(metadata, "image", None) if metadata else None

    soup = BeautifulSoup(html, "html.parser")
    meta_keywords = None
    kw = soup.find("meta", attrs={"name": "keywords"})
    if kw and kw.get("content"):
        meta_keywords = kw["content"]

    if not image_url:
        og_img = soup.find("meta", attrs={"property": "og:image"})
        if og_img and og_img.get("content"):
            image_url = og_img["content"]

    return {
        "status": "ok",
        "content": clean_text(extracted),
        "meta_description": meta_description,
        "meta_keywords": clean_keywords(meta_keywords),
        "image_url": image_url,
    }


async def process_batch(dsn: str, limit: int = 50):
    conn = await asyncpg.connect(dsn)

    rows = await conn.fetch(
        """
        SELECT p.id, p.link FROM posts p
        JOIN sources s ON p.source = s.name
        WHERE (p.content_source IS NULL OR p.content_source != 'html')
          AND p.content_source != 'failed'
          AND p.link IS NOT NULL AND p.link != ''
          AND s.is_active = TRUE
          AND p.source NOT IN (SELECT name FROM sources WHERE is_active = FALSE)
        LIMIT $1
        """,
        limit,
    )

    if not rows:
        print("Žádné články k doplnění.")
        await conn.close()
        return 0

    print(f"Zpracovávám {len(rows)} článků...")

    updated = 0
    failed = 0

    for i, row in enumerate(rows, 1):
        post_id = row["id"]
        url = row["link"]

        try:
            data = await fetch_html(url)

            if data.get("status") != "ok" or not data.get("content"):
                print(f"[{i}/{len(rows)}] FAIL: {post_id} → {data.get('status')}")
                # Označíme jako failed
                await conn.execute(
                    """
                    UPDATE posts SET content = '[N/A]', content_source = 'failed'
                    WHERE id = $1
                    """,
                    post_id,
                )
                failed += 1
                await asyncio.sleep(random.uniform(2.0, 4.0))
                continue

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
                data["content"], data["meta_description"],
                data["meta_keywords"], data["image_url"], post_id,
            )
            updated += 1
            print(f"[{i}/{len(rows)}] OK: {post_id} ({len(data['content'])} znaků)")

            await asyncio.sleep(random.uniform(2.0, 4.0))

        except Exception as e:
            print(f"[{i}/{len(rows)}] ERR: {post_id} - {e}")
            failed += 1
            await asyncio.sleep(3)

    await conn.close()
    print(f"\nHotovo. Doplněno: {updated}, selhalo: {failed}")
    return updated


async def main():
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("Chybí DATABASE_URL")
        sys.exit(1)

    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    await process_batch(dsn, limit)


if __name__ == "__main__":
    asyncio.run(main())