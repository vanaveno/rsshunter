"""
hunter.py — RSS Hunter pro Odroid N2+ (ukládá přímo do PostgreSQL).
"""

import asyncio
import hashlib
import os
import signal
import time
from datetime import datetime, timezone
from typing import Optional

import asyncpg
import feedparser
import httpx
import trafilatura
from bs4 import BeautifulSoup

# Zkusíme importovat langdetect (pokud není, přeskočíme)
try:
    from langdetect import detect
    LANGDETECT_AVAILABLE = True
except ImportError:
    LANGDETECT_AVAILABLE = False
    print("[WARN] langdetect není nainstalován. Detekce jazyka z textu nebude fungovat.")

AGENT = "FeedHunter-RSS/2.0 (Odroid N2+)"

_running = True

def _stop(signum, frame):
    global _running
    _running = False
    print("\n[INFO] Přijat signál, ukončuji po dokončení cyklu...")

# ═══════════════════════════════════════════════════════════
# POMOCNÉ FUNKCE
# ═══════════════════════════════════════════════════════════

def article_id(entry) -> str:
    key = entry.get("id") or entry.get("guid") or entry.get("link", "")
    return hashlib.sha1(key.encode("utf-8")).hexdigest()

def parse_date(entry) -> Optional[datetime]:
    dt = entry.get("published_parsed") or entry.get("updated_parsed")
    if dt:
        return datetime(*dt[:6], tzinfo=timezone.utc)
    return None

def get_content(entry) -> str:
    if entry.get("content"):
        try:
            return entry.content[0].get("value", "")[:10000]
        except (IndexError, AttributeError):
            pass
    return (entry.get("summary", "") or entry.get("description", ""))[:10000]

def get_author(entry) -> str:
    author = entry.get("author", "").strip()
    if author:
        return author
    creator = entry.get("dc_creator", "").strip()
    if creator:
        return creator
    author_detail = entry.get("author_detail")
    if author_detail and isinstance(author_detail, dict):
        return author_detail.get("name", "").strip()
    return ""

def _normalize_tags(tags: list[str]) -> list[str]:
    seen = set()
    out = []
    for t in tags:
        t = (t or "").strip()
        if not t:
            continue
        key = t.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(t)
    return out

def get_categories(entry) -> str:
    tags = entry.get("tags", []) or []
    cats = []
    for tag in tags:
        term = (tag.get("term") or "").strip()
        if term:
            cats.append(term)
    return ",".join(_normalize_tags(cats))

# ═══════════════════════════════════════════════════════════
# DETEKCE JAZYKA
# ═══════════════════════════════════════════════════════════

def get_language(feed, entry, source: dict) -> str:
    """Detekce jazyka v tomto pořadí: RSS → entry → doména → DB → text."""
    source_name = source.get("name", "")
    db_lang = source.get("language", "cs-CZ")

    try:
        lang = (feed.feed.get("language") or "").strip().lower()
        if lang:
            if lang.startswith("en"): return "en"
            if lang.startswith("cs"): return "cs"
            return lang[:2]
    except (AttributeError, KeyError):
        pass

    try:
        lang = (entry.get("language") or "").strip().lower()
        if lang:
            if lang.startswith("en"): return "en"
            if lang.startswith("cs"): return "cs"
            return lang[:2]
    except (AttributeError, KeyError):
        pass

    if source_name:
        if source_name.endswith(".de"): return "de"
        if source_name.endswith(".cz"): return "cs"
        if source_name.endswith(".se"): return "sv"
        if source_name.endswith(".no"): return "no"
        if source_name.endswith(".dk"): return "da"
        if source_name.endswith(".fi"): return "fi"
        if source_name.endswith(".lv"): return "lv"
        if source_name.endswith(".lt"): return "lt"
        if source_name.endswith(".ee"): return "et"
        if source_name.endswith(".com") or source_name.endswith(".org") or source_name.endswith(".net"):
            return "en"

    if db_lang:
        db_lang = db_lang.lower()
        if db_lang.startswith("en"): return "en"
        if db_lang.startswith("cs"): return "cs"
        return db_lang[:2]

    if LANGDETECT_AVAILABLE:
        text = (entry.get("title", "") + " " + entry.get("summary", ""))[:500]
        if len(text) > 20:
            try:
                detected = detect(text)
                if detected.startswith("en"): return "en"
                if detected.startswith("cs"): return "cs"
                return detected[:2]
            except Exception:
                pass

    return "cs"

# ═══════════════════════════════════════════════════════════
# SZN parser
# ═══════════════════════════════════════════════════════════

_SZN_SKIP = {
    "blue", "white", "red",
    "nejnovější", "nejnovejsi",
    "ne do boxíku hp seznamu",
    "právě se děje", "prave se deje",
}

def _parse_szn_sections(url: str) -> dict[str, list[str]]:
    try:
        import xml.etree.ElementTree as ET
        import urllib.request
    except ImportError:
        return {}
    try:
        req = urllib.request.urlopen(url, timeout=30)
        xml_data = req.read()
    except Exception as e:
        print(f"[SZN] Stažení selhalo: {e}")
        return {}
    try:
        root = ET.fromstring(xml_data)
    except Exception as e:
        print(f"[SZN] Parsování selhalo: {e}")
        return {}
    namespaces = {'szn': 'https://www.seznam.cz'}
    result: dict[str, list[str]] = {}
    for item in root.findall('.//item'):
        link_elem = item.find('link')
        if link_elem is None or not link_elem.text:
            continue
        link = link_elem.text.strip()
        if not link:
            continue
        sections_elem = item.find('szn:sections', namespaces)
        if sections_elem is None:
            continue
        values = []
        for val in sections_elem.findall('value'):
            if val.text and val.text.strip():
                v = val.text.strip()
                if v.lower() not in _SZN_SKIP:
                    values.append(v)
        if values:
            result[link] = _normalize_tags(values)
    print(f"[SZN] Naparsováno {len(result)} článků s szn:sections")
    return result

# ═══════════════════════════════════════════════════════════
# META TAGY + CONTENT + OBRÁZEK (HTML)
# ═══════════════════════════════════════════════════════════

async def fetch_meta_tags(url: str) -> dict:
    """Stáhne HTML a vytáhne content, meta description, keywords a obrázek."""
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                return {}

            # 1. Extrakce hlavního obsahu
            extracted = trafilatura.extract(
                resp.text,
                with_metadata=True,
                include_comments=False,
                include_tables=True,
            )

            # 2. Extrakce metadat
            metadata = trafilatura.extract_metadata(resp.text)
            meta_description = metadata.description if metadata else None
            meta_keywords = metadata.keywords if metadata else None
            image_url = metadata.image if metadata else None

            # 3. Fallback: BeautifulSoup pro meta tagy a og:image
            soup = BeautifulSoup(resp.text, "html.parser")

            if not meta_description:
                md = soup.find("meta", attrs={"name": "description"})
                if md and md.get("content"):
                    meta_description = md["content"]

            if not meta_keywords:
                mk = soup.find("meta", attrs={"name": "keywords"})
                if mk and mk.get("content"):
                    meta_keywords = mk["content"]

            if not image_url:
                og_img = soup.find("meta", attrs={"property": "og:image"})
                if og_img and og_img.get("content"):
                    image_url = og_img["content"]
                else:
                    # Zkus první <img> v článku
                    img = soup.find("img")
                    if img and img.get("src"):
                        image_url = img["src"]

            return {
                "content": extracted,
                "meta_description": meta_description,
                "meta_keywords": meta_keywords,
                "image_url": image_url,
            }
    except Exception as e:
        print(f"[META ERR] {url}: {e}")
        return {}

# ═══════════════════════════════════════════════════════════
# STAHOVÁNÍ ZDROJE
# ═══════════════════════════════════════════════════════════

async def fetch_source(conn, source: dict, limit: int = 0) -> int:
    url = source.get("feed_xml") or source.get("base_url")
    if not url:
        return 0

    source_name = source["name"]
    template = source.get("template", "standard")

    szn_map = {}
    if template == "szn":
        szn_map = _parse_szn_sections(url)
        if not szn_map:
            print(f"[SZN] {source_name}: szn:sections se nepodařilo naparsovat, přeskakuji feed.")
            return 0

    feed = feedparser.parse(url, agent=AGENT)
    entries = feed.entries
    if limit > 0:
        entries = entries[:limit]

    inserted = 0
    for e in entries:
        link = e.get("link", "")
        if not link:
            continue

        title = e.get("title", "").strip()
        summary = (e.get("summary", "") or e.get("description", ""))[:1000]
        content = get_content(e)
        author = get_author(e)

        if template == "szn":
            rss_categories = ",".join(szn_map.get(link, []))
        else:
            rss_categories = get_categories(e)

        category_raw = f"{source.get('type', 'news')}:{rss_categories}" if rss_categories else source.get('type', 'news')

        lang = get_language(feed, e, source)

        published = parse_date(e)
        fetched_at = datetime.now(timezone.utc)

        # Stáhni HTML (content, meta, obrázek)
        meta = await fetch_meta_tags(link)

        # Pokud RSS neobsahuje content, vezmi ho z HTML
        content_final = content if content and len(content) > 100 else meta.get("content")
        if meta.get("content") and len(meta.get("content")) > len(content or ""):
            content_final = meta.get("content")

        try:
            result = await conn.execute("""
                INSERT INTO posts (
                    id, source, title, link, summary, content, author,
                    category_raw, lang, published, fetched_at, status,
                    meta_description, meta_keywords, image_url, content_source
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
                ON CONFLICT (id) DO NOTHING
            """, 
                article_id(e), source_name, title, link, summary, content_final, author,
                category_raw, lang, published, fetched_at, 0,
                meta.get("meta_description"),
                meta.get("meta_keywords"),
                meta.get("image_url"),
                "html" if meta.get("content") and len(meta.get("content")) > len(content or "") else "rss",
            )
            if result == "INSERT 0 1":
                inserted += 1
        except Exception as ex:
            print(f"[ERR] {source_name} / {title[:30]}: {ex}")

    return inserted

# ═══════════════════════════════════════════════════════════
# HLAVNÍ CYKLUS
# ═══════════════════════════════════════════════════════════

async def run_once(dsn: str, limit: int = 0, only_active: bool = True, source_name: str = None):
    print(f"=== rssHunter | {datetime.now().isoformat(timespec='seconds')} ===")

    conn = await asyncpg.connect(dsn)

    query = "SELECT * FROM sources"
    conditions = []
    params = []

    if only_active:
        conditions.append("is_active = TRUE")
    if source_name:
        conditions.append("name = $1")
        params.append(source_name)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    sources = await conn.fetch(query, *params)

    print(f"[INFO] Nalezeno {len(sources)} zdrojů (limit: {limit if limit > 0 else 'vše'}).")

    total_new = 0
    for source in sources:
        try:
            added = await fetch_source(conn, dict(source), limit)
            total_new += added
            print(f"[OK] {source['name']:<20} nových: {added}")
        except Exception as e:
            print(f"[ERR] {source['name']}: {e}")

    await conn.close()
    print(f"--- celkem nových: {total_new} ---\n")
    return total_new

async def main():
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("Chybí DATABASE_URL")
        return

    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="Počet článků na zdroj (0 = vše)")
    parser.add_argument("--only-active", action="store_true", default=True, help="Jen aktivní zdroje")
    parser.add_argument("--source", type=str, default=None, help="Název konkrétního zdroje")
    args = parser.parse_args()

    print(f"rssHunter N spuštěn. Limit: {args.limit if args.limit > 0 else 'vše'}")
    await run_once(dsn, limit=args.limit, only_active=args.only_active, source_name=args.source)

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    asyncio.run(main())