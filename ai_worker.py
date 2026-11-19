"""
ai_worker.py — AI worker pro rssHunter (N), Varianta A.

Bere články z fronty (pipeline_state='pending') a dělá:
  1. Stáhne HTML (trafilatura + curl_cffi při 403)
  2. Přeloží (LibreTranslate na PC)
  3. AI analýza:
     - BERT klasifikace (fh-bert na PC)
     - KeyBERT keywords (fh-bert na PC)
     - NER entities (fh-bert na PC)
     - Ollama summary + emotion + plusminus + price (druhá Ollama na PC, gemma3:4b)
  4. Uloží do rssHunter DB (pipeline_state='done')

Běží na N. AI služby jsou na PC (LAN).
"""
import asyncio
import json
import os
import re
import sys
import time

import aiohttp
import asyncpg

# ═══════════════════════════════════════════════════════════
# KONFIGURACE
# ═══════════════════════════════════════════════════════════
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    print("Chybí DATABASE_URL")
    sys.exit(1)

# PC v LAN
PC_IP = os.getenv("PC_IP", "192.168.1.56")
BERT_URL = os.getenv("BERT_URL", f"http://{PC_IP}:5002").rstrip("/")
OLLAMA_URL = os.getenv("OLLAMA_URL", f"http://{PC_IP}:11435").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")
LIBRETRANSLATE_URL = os.getenv("LIBRETRANSLATE_URL", f"http://{PC_IP}:5000").rstrip("/")

# Chování
LOOP_PAUSE = float(os.getenv("LOOP_PAUSE", "3"))
MAX_ERRORS = int(os.getenv("MAX_ERRORS", "9999"))
FETCH_TIMEOUT = int(os.getenv("FETCH_TIMEOUT", "30"))
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))
BERT_TIMEOUT = int(os.getenv("BERT_TIMEOUT", "60"))
LIBRE_TIMEOUT = int(os.getenv("LIBRE_TIMEOUT", "60"))

print(f"[AI WORKER] DB={DATABASE_URL.split('@')[-1]}")
print(f"[AI WORKER] BERT={BERT_URL} | Ollama={OLLAMA_URL} ({OLLAMA_MODEL}) | Libre={LIBRETRANSLATE_URL}")


# ═══════════════════════════════════════════════════════════
# DB — fronta
# ═══════════════════════════════════════════════════════════

async def get_pending(conn, limit: int = 1) -> list[dict]:
    # Timeout — vrať zaseknuté
    await conn.execute("""
        UPDATE posts
        SET pipeline_state = 'pending', pipeline_started_at = NULL
        WHERE pipeline_state = 'processing'
          AND pipeline_started_at < NOW() - INTERVAL '20 minutes'
    """)

    # Vezmi pending (nepřeložené první, pak novější)
    rows = await conn.fetch("""
        UPDATE posts
        SET pipeline_state = 'processing',
            pipeline_started_at = NOW()
        WHERE id IN (
            SELECT id FROM posts
            WHERE pipeline_state = 'pending'
            ORDER BY
              CASE
                WHEN tx_title IS NULL OR tx_title = '' THEN 0
                ELSE 1
              END,
              fetched_at DESC NULLS LAST
            LIMIT $1
            FOR UPDATE SKIP LOCKED
        )
        RETURNING id, source, title, summary, content, lang, link,
                  meta_description, meta_keywords, image_url, content_source,
                  tx_title
    """, limit)
    return [dict(r) for r in rows]


async def save_done(conn, post_id: str, payload: dict):
    await conn.execute("""
        UPDATE posts SET
            content = COALESCE($1, content),
            content_source = COALESCE($2, content_source),
            image_url = COALESCE($3, image_url),
            meta_description = COALESCE($4, meta_description),
            meta_keywords = COALESCE($5, meta_keywords),
            tx_title = COALESCE($6, tx_title),
            tx_summary = COALESCE($7, tx_summary),
            tx_content = COALESCE($8, tx_content),
            ai_summary = $9,
            keywords = $10,
            bert_entities = $11,
            bert_label = $12,
            bert_score = $13,
            ai_processed_at = NOW(),
            pipeline_state = 'done',
            pipeline_started_at = NULL,
            pipeline_error = NULL
        WHERE id = $14
    """,
        payload.get("content"), payload.get("content_source"),
        payload.get("image_url"), payload.get("meta_description"),
        payload.get("meta_keywords"),
        payload.get("tx_title"), payload.get("tx_summary"),
        payload.get("tx_content"),
        payload.get("ai_summary"), payload.get("keywords"),
        payload.get("bert_entities"), payload.get("bert_label"),
        payload.get("bert_score"),
        post_id,
    )


async def save_failed(conn, post_id: str, error: str):
    await conn.execute("""
        UPDATE posts
        SET pipeline_state = 'failed',
            pipeline_error = $1,
            pipeline_started_at = NULL
        WHERE id = $2
    """, error[:500], post_id)


# ═══════════════════════════════════════════════════════════
# KROK 1 — STÁHNI HTML
# ═══════════════════════════════════════════════════════════

async def fetch_html(url: str) -> dict:
    import trafilatura
    from bs4 import BeautifulSoup
    
    try:
        from curl_cffi.requests import AsyncSession as CurlSession
        has_curl = True
    except ImportError:
        has_curl = False

    if not url or not url.startswith("http") or url.count("http") > 1:
        return {"status": "invalid"}

    # Kompletní hlavičky prohlížeče (pro obejití Seznamu a podobných)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "cs-CZ,cs;q=0.9,en;q=0.5",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
    }

    html = None
    status = None

    # 1) PRIMÁRNĚ curl_cffi (tváří se jako Chrome)
    if has_curl:
        try:
            async with CurlSession(impersonate="chrome120") as cs:
                r = await cs.get(url, headers=headers, timeout=FETCH_TIMEOUT)
                status = r.status_code
                if r.status_code == 200:
                    html = r.text
        except Exception as e:
            print(f"[HTML ERR] curl_cffi {url}: {e}")

    # 2) FALLBACK: aiohttp (pokud curl_cffi selhal)
    if not html:
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=headers,
                                 timeout=aiohttp.ClientTimeout(total=FETCH_TIMEOUT),
                                 allow_redirects=True) as r:
                    status = r.status
                    if r.status == 200:
                        html = await r.text()
        except Exception as e:
            print(f"[HTML ERR] aiohttp {url}: {e}")

    if not html:
        return {"status": f"http_{status}" if status else "error"}

    extracted = trafilatura.extract(html, with_metadata=False, include_comments=False, include_tables=True)
    metadata = trafilatura.extract_metadata(html)
    meta_desc = getattr(metadata, "description", None) if metadata else None
    image_url = getattr(metadata, "image", None) if metadata else None

    # Detekce chybové stránky
    if not extracted or len(extracted) < 150:
        return {"status": "blocked_or_short"}

    extracted_lower = extracted.lower()
    error_patterns = [
        "přístup odepřen", "access denied", "403 forbidden", 
        "načítání webové stránky", "načtení stránky", "nepodařilo správně načíst",
        "page failed to load", "cloudflare", "captcha",
        "stránka nenalezena", "404 not found", "stránka neexistuje",
        "něco nám brání", "something is preventing"
    ]
    for pattern in error_patterns:
        if pattern in extracted_lower:
            return {"status": "blocked_or_error_page"}

    soup = BeautifulSoup(html, "html.parser")
    meta_kw = None
    kw = soup.find("meta", attrs={"name": "keywords"})
    if kw and kw.get("content"):
        meta_kw = kw["content"]
    if not image_url:
        og = soup.find("meta", attrs={"property": "og:image"})
        if og and og.get("content"):
            image_url = og["content"]

    return {
        "status": "ok",
        "content": (extracted or "").strip(),
        "meta_description": meta_desc,
        "meta_keywords": meta_kw,
        "image_url": image_url,
    }
# ═══════════════════════════════════════════════════════════
# KROK 2 — PŘEKLAD (LibreTranslate)
# ═══════════════════════════════════════════════════════════

async def _libretranslate(text: str, source: str = "auto", target: str = "cs", timeout: int = 60) -> str:
    if not text or not text.strip():
        return ""
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{LIBRETRANSLATE_URL}/translate",
                json={"q": text[:5000], "source": source, "target": target, "format": "text"},
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as r:
                if r.status == 200:
                    return (await r.json()).get("translatedText", "").strip()
                print(f"[LIBRE] HTTP {r.status}")
    except Exception as e:
        print(f"[LIBRE ERR] {e}")
    return ""


async def translate_article(title: str, content: str, meta_desc: str, lang: str) -> dict:
    if not lang or lang.lower().startswith("cs"):
        return {}
    out = {}
    if title:
        out["tx_title"] = await _libretranslate(title, source=lang, target="cs")
    if meta_desc:
        out["tx_meta_description"] = await _libretranslate(meta_desc, source=lang, target="cs")
    if content:
        out["tx_content"] = await _libretranslate(content[:5000], source=lang, target="cs", timeout=90)
    return out


# ═══════════════════════════════════════════════════════════
# KROK 3 — AI (BERT + Ollama)
# ═══════════════════════════════════════════════════════════

async def classify_with_bert(text: str) -> dict:
    if not text or len(text.strip()) < 20:
        return {"type": "unknown", "score": 0.0}
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{BERT_URL}/classify",
                json={"text": text[:2000]},
                timeout=aiohttp.ClientTimeout(total=BERT_TIMEOUT),
            ) as r:
                if r.status == 200:
                    return await r.json()
    except Exception as e:
        print(f"[BERT ERR] {e}")
    return {"type": "unknown", "score": 0.0}


async def extract_keywords(text: str, top_n: int = 15) -> list[dict]:
    if not text or len(text.strip()) < 50:
        return []
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{BERT_URL}/keywords",
                json={"text": text[:2000], "top_n": top_n},
                timeout=aiohttp.ClientTimeout(total=BERT_TIMEOUT),
            ) as r:
                if r.status == 200:
                    return (await r.json()).get("keywords", [])
    except Exception as e:
        print(f"[KEYBERT ERR] {e}")
    return []


async def extract_entities(text: str) -> list[dict]:
    if not text or len(text.strip()) < 50:
        return []
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{BERT_URL}/entities",
                json={"text": text[:2000]},
                timeout=aiohttp.ClientTimeout(total=BERT_TIMEOUT),
            ) as r:
                if r.status == 200:
                    return (await r.json()).get("entities", [])
    except Exception as e:
        print(f"[NER ERR] {e}")
    return []


def _parse_ollama_json(raw: str) -> dict:
    """Robustní parsování JSON z Ollama odpovědi."""
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    match = re.search(r'\{.*\}', raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return {}


async def analyze_with_ollama(text: str) -> dict:
    """Ollama summary + emotion + plusminus + price."""
    if not text or len(text.strip()) < 50:
        return {}

    prompt = f"""Analyzuj následující text. Vrať POUZE validní JSON v tomto formátu:
{{
  "short": "shrnutí v 2-3 větách česky",
  "emotion": "pozitivní|neutrální|negativní",
  "plusminus": ["pro: ...", "proti: ..."],
  "price": 0.0,
  "currency": "CZK"
}}

Text:
{text[:3000]}
"""
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.2},
                },
                timeout=aiohttp.ClientTimeout(total=OLLAMA_TIMEOUT),
            ) as r:
                if r.status == 200:
                    data = await r.json()
                    raw = data.get("response", "").strip()
                    return _parse_ollama_json(raw)
    except Exception as e:
        print(f"[OLLAMA ERR] {e}")
    return {}


# ═══════════════════════════════════════════════════════════
# KOLO — jeden článek skrz celý řetěz
# ═══════════════════════════════════════════════════════════

async def process_one(conn, item: dict) -> tuple[bool, str]:
    post_id = item["id"]
    link = item.get("link") or ""
    lang = item.get("lang") or "en"
    title = item.get("title") or ""
    rss_content = item.get("content") or ""
    existing_tx_title = item.get("tx_title") or ""

    print(f"\n{'='*60}\n[KOLO] {post_id} | {lang} | {title[:60]}")
    t0 = time.time()

    # 1) Stáhni HTML
    html_data = await fetch_html(link)
    
    # 🚨 OPRAVA: Detekce chybové stránky i v RSS contentu
    if html_data.get("status") != "ok":
        # Zkontroluj, jestli RSS content neobsahuje chybovou hlášku
        rss_lower = rss_content.lower()
        rss_error_patterns = [
            "načtení stránky", "page failed to load", "přístup odepřen",
            "něco nám brání", "something is preventing", "blocked",
            "přístup odepřen", "captcha", "cloudflare"
        ]
        rss_has_error = any(pattern in rss_lower for pattern in rss_error_patterns)
        
        # Pokud je RSS příliš krátké, nebo obsahuje chybu, vyhodit
        if len(rss_content) < 300 or rss_has_error:
            return False, f"fetch_failed (status={html_data.get('status')}, rss_error={rss_has_error})"
        
        content = rss_content
        print(f"[WARN] HTML selhalo ({html_data.get('status')}), používám RSS content ({len(content)} znaků)")
    else:
        content = html_data.get("content") or rss_content

    if not content or len(content) < 150:
        return False, f"too_short ({len(content)} chars)"

    # 2) Překlad (jen pokud ještě nemá tx_title)
    tx = {}
    if not existing_tx_title.strip():
        tx = await translate_article(
            title, content,
            html_data.get("meta_description") or "",
            lang,
        )

    # 3) AI (BERT + Ollama)
    bert = await classify_with_bert(content)
    kw = await extract_keywords(content)
    ents = await extract_entities(content)
    ollama_data = await analyze_with_ollama(content)

    ai_summary = ollama_data.get("short") or None
    
    # 4) Ulož
    payload = {
        "content": content,
        "content_source": "html" if html_data.get("status") == "ok" else "rss",
        "image_url": html_data.get("image_url"),
        "meta_description": html_data.get("meta_description"),
        "meta_keywords": html_data.get("meta_keywords"),
        "tx_title": tx.get("tx_title") or existing_tx_title or None,
        "tx_summary": None,
        "tx_content": tx.get("tx_content"),
        "ai_summary": ai_summary,
        "keywords": json.dumps(kw, ensure_ascii=False) if kw else None,
        "bert_entities": json.dumps(ents, ensure_ascii=False) if ents else None,
        "bert_label": bert.get("type"),
        "bert_score": float(bert.get("score", 0.0)),
    }
    await save_done(conn, post_id, payload)
    elapsed = time.time() - t0
    print(f"[KOLO OK] {post_id} za {elapsed:.1f}s | label={bert.get('type')} | kw={len(kw)} | ents={len(ents)}")
    print(f"           summary={ai_summary[:100] if ai_summary else '(none)'}")
    return True, ""

# ═══════════════════════════════════════════════════════════
# HLAVNÍ SMYČKA
# ═══════════════════════════════════════════════════════════

async def main_loop():
    print(f"[AI WORKER] Start.")
    conn = await asyncpg.connect(DATABASE_URL)
    errors = 0
    try:
        while True:
            try:
                items = await get_pending(conn, limit=1)
                if not items:
                    print("[LOOP] Fronta prázdná, spím 30 s…")
                    await asyncio.sleep(30)
                    continue

                item = items[0]
                ok, err = await process_one(conn, item)
                if not ok:
                    await save_failed(conn, item["id"], err)
                    errors += 1
                    print(f"[LOOP] Chyba ({errors}/{MAX_ERRORS}): {err}")
                    if errors >= MAX_ERRORS:
                        print("[LOOP] Příliš mnoho chyb v řadě, končím.")
                        return
                else:
                    errors = 0

                await asyncio.sleep(LOOP_PAUSE)

            except Exception as e:
                print(f"[LOOP ERR] {e}")
                await asyncio.sleep(10)
                errors += 1
                if errors >= MAX_ERRORS:
                    return
    finally:
        await conn.close()


async def run_once():
    conn = await asyncpg.connect(DATABASE_URL)
    try:
        items = await get_pending(conn, limit=1)
        if not items:
            print("[ONCE] Fronta prázdná.")
            return
        ok, err = await process_one(conn, items[0])
        if not ok:
            await save_failed(conn, items[0]["id"], err)
    finally:
        await conn.close()


if __name__ == "__main__":
    if "--once" in sys.argv:
        asyncio.run(run_once())
    else:
        asyncio.run(main_loop())