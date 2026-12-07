"""
hunter.py — RSS Hunter pro Odroid N2+ (ukládá přímo do PostgreSQL).
Podporuje více RSS URL oddělených pomocí '|'.
"""

import asyncio
import hashlib
import os
import re
import html
import signal
import time
from datetime import datetime, timezone, timedelta
from typing import Optional

import asyncpg
import feedparser
import httpx
from bs4 import BeautifulSoup

CET = timezone(timedelta(hours=1))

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
        utc_dt = datetime(*dt[:6], tzinfo=timezone.utc)
        return utc_dt.astimezone(CET)
    return None

def clean_html_text(text: str) -> str:
    """Odstraní HTML tagy a převede HTML entity na normální znaky."""
    if not text:
        return ""
    # 1. Odstranění HTML tagů
    text = re.sub(r'<[^>]+>', '', text)
    # 2. Převod HTML entit (např. &mdash; -> —, &rsquo; -> ')
    text = html.unescape(text)
    # 3. Očištění přebytečných mezer
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def get_content(entry) -> str:
    if entry.get("content"):
        try:
            raw = entry.content[0].get("value", "")[:10000]
        except (IndexError, AttributeError):
            raw = ""
    else:
        raw = (entry.get("summary", "") or entry.get("description", ""))[:10000]
    return clean_html_text(raw)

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
        if source_name.endswith(".no"): return "nb"
        if source_name.endswith(".dk"): return "da"
        if source_name.endswith(".fi"): return "fi"
        if source_name.endswith(".lv"): return "lv"
        if source_name.endswith(".lt"): return "lt"
        if source_name.endswith(".ee"): return "et"
        if source_name.endswith(".es"): return "es"   # Španělsko
        if source_name.endswith(".fr"): return "fr"   # Francie
        if source_name.endswith(".it"): return "it"   # Itálie
        if source_name.endswith(".pl"): return "pl"   # Polsko
        if source_name.endswith(".ru"): return "ru"   # Rusko
        if source_name.endswith(".ua"): return "uk"   # Ukrajina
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
# META TAGY (HTML)
# ═══════════════════════════════════════════════════════════

async def fetch_meta_tags(url: str) -> dict:
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=10) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                return {}
            soup = BeautifulSoup(resp.text, "html.parser")
            meta_desc = soup.find("meta", attrs={"name": "description"})
            meta_keywords = soup.find("meta", attrs={"name": "keywords"})
            return {
                "meta_description": meta_desc["content"] if meta_desc and meta_desc.get("content") else None,
                "meta_keywords": meta_keywords["content"] if meta_keywords and meta_keywords.get("content") else None,
            }
    except Exception as e:
        print(f"[META ERR] {url}: {e}")
        return {}

# ═══════════════════════════════════════════════════════════
# STAHOVÁNÍ ZDROJE (S PODPOROU VÍCE URL)
# ═══════════════════════════════════════════════════════════

async def fetch_source(conn, source: dict, limit: int = 0) -> int:
    urls_str = source.get("feed_xml") or source.get("base_url") or ""
    if not urls_str:
        return 0

    urls = [u.strip() for u in urls_str.split("|") if u.strip()]
    if not urls:
        return 0

    source_name = source["name"]
    template = source.get("template", "standard")
    total_inserted = 0

    for url in urls:
        print(f"[FEED] {source_name} -> {url}")

        szn_map = {}
        if template == "szn":
            szn_map = _parse_szn_sections(url)
            if not szn_map:
                print(f"[SZN] {source_name}: szn:sections se nepodařilo naparsovat pro {url}, přeskakuji.")
                continue

        feed = feedparser.parse(url, agent=AGENT)
        entries = feed.entries
        if limit > 0:
            entries = entries[:limit]

        for e in entries:
            link = e.get("link", "")
            if not link:
                continue

            title = e.get("title", "").strip()
            
            # Očištění summary
            raw_summary = (e.get("summary", "") or e.get("description", ""))[:1000]
            summary = clean_html_text(raw_summary)
            
            content = get_content(e)
            author = get_author(e)

            if template == "szn":
                rss_categories = ",".join(szn_map.get(link, []))
            else:
                rss_categories = get_categories(e)

            category_raw = f"{source.get('type', 'news')}:{rss_categories}" if rss_categories else source.get('type', 'news')

            lang = get_language(feed, e, source)
            published = parse_date(e)
            fetched_at = datetime.now(CET)

            meta = await fetch_meta_tags(link)

            try:
                result = await conn.execute("""
                    INSERT INTO posts (
                        id, source, title, link, summary, content, author,
                        category_raw, lang, published, fetched_at, status,
                        meta_description, meta_keywords
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                    ON CONFLICT (id) DO NOTHING
                """, 
                    article_id(e), source_name, title, link, summary, content, author,
                    category_raw, lang, published, fetched_at, 0,
                    meta.get("meta_description"),
                    meta.get("meta_keywords"),
                )
                if result == "INSERT 0 1":
                    total_inserted += 1
            except Exception as ex:
                print(f"[ERR] {source_name} / {title[:30]}: {ex}")

    return total_inserted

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