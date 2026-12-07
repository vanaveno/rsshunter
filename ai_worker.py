"""
ai_worker.py — Worker na Odroidu N, který zpracovává frontu článků.
Stahuje HTML, volá BERT a Ollamu na PC a ukládá výsledky.
"""

import os
import asyncio
import html
import json
import logging
import random
import re
from urllib.parse import urlparse

import asyncpg
import httpx
from curl_cffi import requests as curl_requests
import trafilatura

# ═══════════════════════════════════════════════════════════
# KONFIGURACE
# ═══════════════════════════════════════════════════════════

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://rsshunter:rsshunter_pass@localhost:5433/rsshunter")
PC_AI_URL = os.getenv("PC_AI_URL", "http://192.168.1.56:8000") # IP tvého PC s BERT/Ollamou
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://192.168.1.56:11435")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")

# Kolik článků vzít najednou (batch)
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "10"))
# Jak dlouho čekat mezi kontrolami fronty (sekundy)
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "10"))
# Minimální délka summary pro fallback, když selže stažení HTML
MIN_SUMMARY_LEN = int(os.getenv("MIN_SUMMARY_LEN", "150"))

BLOCK_MARKERS = (
    "cmp.seznam.cz",
    "Něco nám brání v načtení stránky",
    "Unable to load",
)

SLOW_DOMAINS = ("novinky.cz", "seznamzpravy.cz")

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "cs-CZ,cs;q=0.9,en;q=0.8",
    "Referer": "https://www.seznam.cz/",
    "Upgrade-Insecure-Requests": "1",
}

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
log = logging.getLogger("ai_worker")

# ═══════════════════════════════════════════════════════════
# POMOCNÉ FUNKCE
# ═══════════════════════════════════════════════════════════

def is_blocked_page(text: str) -> bool:
    """Ověří, zda text neobsahuje signatury anti-bot / CMP blokování."""
    if not text:
        return False
    return any(marker in text for marker in BLOCK_MARKERS)

def clean_text(text: str) -> str:
    """Odstraní HTML entity, přebytečné mezery, HTML tagy a blokovací stránky."""
    if not text:
        return ""
    if is_blocked_page(text):
        return ""
    text = html.unescape(text)
    text = re.sub(r'<[^>]+>', '', text)
    text = text.strip()
    if is_blocked_page(text):
        return ""
    return text

def _extract_html_sync(url: str) -> tuple[str, bool]:
    """Synchronně stáhne HTML přes curl_cffi (případně httpx) a vytáhne text přes trafilatura."""
    host = (urlparse(url).hostname or "").lower()
    is_slow = any(dom in host for dom in SLOW_DOMAINS)

    # 1. Pokus: curl_cffi
    try:
        response = curl_requests.get(
            url,
            headers=BROWSER_HEADERS,
            impersonate="chrome120",
            timeout=20,
        )
        if response.status_code == 200:
            if is_blocked_page(response.text):
                log.warning(f"Detekována blokovací stránka (curl_cffi) pro {url}")
                return "", True
            extracted = trafilatura.extract(
                response.text,
                include_comments=False,
                include_tables=True,
                favor_precision=True,
            )
            cleaned = clean_text(extracted or "")
            if cleaned:
                return cleaned, False
    except Exception as e:
        log.warning(f"curl_cffi selhal pro {url}: {e}")

    # 2. Pokus: httpx s lepšími hlavičkami
    try:
        with httpx.Client(headers=BROWSER_HEADERS, follow_redirects=True, timeout=20) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                if is_blocked_page(resp.text):
                    log.warning(f"Detekována blokovací stránka (httpx) pro {url}")
                    return "", True
                extracted = trafilatura.extract(
                    resp.text,
                    include_comments=False,
                    include_tables=True,
                    favor_precision=True,
                )
                cleaned = clean_text(extracted or "")
                if cleaned:
                    return cleaned, False
    except Exception as e:
        log.warning(f"httpx selhal pro {url}: {e}")

    return "", is_slow

async def fetch_html_content(url: str) -> tuple[str, bool]:
    """Asynchronně stáhne HTML obsah URL s náhodnou prodlevou podle rychlosti domény."""
    if not url:
        return "", False

    host = (urlparse(url).hostname or "").lower()
    is_slow = any(dom in host for dom in SLOW_DOMAINS)

    # Zpomalení před dotazem
    delay = random.uniform(5.0, 9.0) if is_slow else random.uniform(1.5, 3.0)
    await asyncio.sleep(delay)

    content, blocked = await asyncio.to_thread(_extract_html_sync, url)

    if blocked and is_slow:
        # Dodatečný odklad při blokování na pomalých doménách
        await asyncio.sleep(random.uniform(5.0, 10.0))

    return content, blocked

async def call_bert(text: str) -> dict:
    """Zavolá BERT server pro klasifikaci (s prahem skóre), klíčová slova a rozpoznání entit."""
    if not text:
        return {"label": "unknown", "score": 0.0, "keywords": "[]", "entities": "[]"}

    BERT_URL = "http://192.168.1.56:5002"

    result = {
        "label": "unknown",
        "score": 0.0,
        "keywords": "[]",
        "entities": "[]"
    }

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            # 1. Klasifikace
            try:
                resp = await client.post(
                    f"{BERT_URL}/classify",
                    json={"text": text[:2000], "max_length": 512}
                )
                if resp.status_code == 200:
                    data = resp.json()
                    raw_label = data.get("type", "unknown")
                    raw_score = float(data.get("score", 0.0))
                    
                    # KONTROLA: Pokud je skóre nízké, ignorujeme klasifikaci
                    if raw_score < 0.6:
                        result["label"] = "unknown"
                        result["score"] = raw_score
                    else:
                        result["label"] = raw_label
                        result["score"] = raw_score
            except Exception as e:
                log.warning(f"BERT /classify selhal: {e}")

            # 2. Klíčová slova
            try:
                resp = await client.post(
                    f"{BERT_URL}/keywords",
                    json={"text": text[:2000], "top_n": 15}
                )
                if resp.status_code == 200:
                    data = resp.json()
                    result["keywords"] = json.dumps(data.get("keywords", []), ensure_ascii=False)
            except Exception as e:
                log.warning(f"BERT /keywords selhal: {e}")

            # 3. Entity
            try:
                resp = await client.post(
                    f"{BERT_URL}/entities",
                    json={"text": text[:2000]}
                )
                if resp.status_code == 200:
                    data = resp.json()
                    result["entities"] = json.dumps(data.get("entities", []), ensure_ascii=False)
            except Exception as e:
                log.warning(f"BERT /entities selhal: {e}")

    except Exception as e:
        log.error(f"BERT celkově selhal: {e}")

    return result

async def call_ollama(text: str, title: str) -> str:
    """Pošle titulek a text článku Ollamě a vrátí vyčištěné české shrnutí."""
    if not text:
        return ""

    prompt = f"""Jsi novinář. Napiš stručné české shrnutí tohoto článku (max 3 věty).
Titulek: {title}
Text: {text[:4000]}
Shrnutí:"""

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.3}
                }
            )
            if resp.status_code == 200:
                data = resp.json()
                return clean_text(data.get("response", ""))
    except Exception as e:
        log.error(f"Ollama selhala: {e}")

    return ""

# ═══════════════════════════════════════════════════════════
# HLAVNÍ SMYČKA
# ═══════════════════════════════════════════════════════════

async def process_post(post: asyncpg.Record, db_pool: asyncpg.Pool):
    """Zpracuje jeden článek: zajistí obsah (HTML/summary), zavolá BERT a Ollamu a uloží výsledek."""
    post_id = post["id"]
    url = post["link"]
    title = post["title"]
    content = clean_text(post["content"] or "")
    summary = clean_text(post["summary"] or "")

    log.info(f"Zpracovávám: {title[:50]}... (ID: {post_id})")

    # 1. Získáme HTML obsah (pokud ho ještě nemáme)
    if not content or len(content) < 200:
        log.info(f"  -> Stahuji HTML z {url}")
        html_content, was_blocked = await fetch_html_content(url)
        if html_content:
            content = html_content
            async with db_pool.acquire() as conn:
                await conn.execute(
                    "UPDATE posts SET content = $1, content_source = 'html', pipeline_error = NULL WHERE id = $2",
                    content, post_id
                )
        elif summary and len(summary) >= MIN_SUMMARY_LEN:
            log.info(f"  -> HTML nedostupné/blokované, používám summary ({len(summary)} znaků)")
            content = summary
            async with db_pool.acquire() as conn:
                await conn.execute(
                    "UPDATE posts SET content = $1, content_source = 'summary' WHERE id = $2",
                    content, post_id
                )
        else:
            err_msg = "Blokováno CMP/anti-bot" if was_blocked else "Nepodařilo se stáhnout HTML"
            log.warning(f"  -> {err_msg} pro {post_id} (bez dostatečného summary)")
            async with db_pool.acquire() as conn:
                await conn.execute(
                    """UPDATE posts SET pipeline_state = 'pending',
                       pipeline_error = $1,
                       ai_started_at = NULL WHERE id = $2""",
                    err_msg, post_id
                )
            return

    # 2. Voláme BERT (klasifikace, keywords, entity)
    log.info(f"  -> Volám BERT...")
    bert_result = await call_bert(content)

    # 3. Voláme Ollamu (shrnutí)
    log.info(f"  -> Volám Ollamu...")
    ai_summary = await call_ollama(content, title)

    # 4. Uložíme výsledky a zkontrolujeme, zda máme summary
    async with db_pool.acquire() as conn:
        await conn.execute(
            """UPDATE posts SET
                bert_label = $1, bert_score = $2,
                keywords = $3, bert_entities = $4,
                ai_summary = $5
            WHERE id = $6""",
            bert_result["label"], bert_result["score"],
            bert_result["keywords"], bert_result["entities"],
            ai_summary, post_id
        )

        # KONTROLA: Pokud je AI summary prázdné, vrátíme do fronty!
        if not ai_summary or not ai_summary.strip():
            log.warning(f"  -> CHYBA: AI summary je prázdné, vracím do fronty.")
            await conn.execute(
                """UPDATE posts SET
                    pipeline_state = 'pending',
                    pipeline_error = 'Ollama nevrátila summary',
                    ai_started_at = NULL
                WHERE id = $1""",
                post_id
            )
        else:
            log.info(f"  -> Hotovo! Ukládám jako 'done'.")
            await conn.execute(
                """UPDATE posts SET
                    pipeline_state = 'done',
                    pipeline_error = NULL,
                    ai_processed_at = NOW(),
                    ai_started_at = NULL
                WHERE id = $1""",
                post_id
            )

async def worker_loop():
    """Hlavní nekonečná smyčka workeru, která vybírá čekající články z DB a předává je ke zpracování."""
    log.info("Spouštím AI worker...")

    pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=5)

    while True:
        try:
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    """SELECT id, title, link, content, summary, source
                       FROM posts
                       WHERE pipeline_state = 'pending'
                       AND (pipeline_error IS NULL OR pipeline_error NOT IN ('Nepodařilo se stáhnout HTML', 'Blokováno CMP/anti-bot'))
                       AND ai_started_at IS NULL
                       ORDER BY fetched_at ASC
                       LIMIT $1""",
                    BATCH_SIZE
                )

                if not rows:
                    await asyncio.sleep(POLL_INTERVAL)
                    continue

                ids = [r["id"] for r in rows]
                await conn.execute(
                    "UPDATE posts SET ai_started_at = NOW() WHERE id = ANY($1::text[])",
                    ids
                )

            for row in rows:
                try:
                    await process_post(row, pool)
                except Exception as e:
                    log.error(f"Chyba při zpracování {row['id']}: {e}")
                    async with pool.acquire() as conn:
                        await conn.execute(
                            """UPDATE posts SET
                                pipeline_state = 'pending',
                                pipeline_error = $1,
                                ai_started_at = NULL
                            WHERE id = $2""",
                            str(e), row["id"]
                        )

                await asyncio.sleep(3)

        except Exception as e:
            log.error(f"Hlavní smyčka selhala: {e}")
            await asyncio.sleep(10)

if __name__ == "__main__":
    asyncio.run(worker_loop())