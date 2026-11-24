"""
ai_worker.py — Worker na Odroidu N, který zpracovává frontu článků.
Stahuje HTML, volá BERT a Ollamu na PC a ukládá výsledky.
"""

import os
import asyncio
import html
import json
import logging
import re
from datetime import datetime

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

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
log = logging.getLogger("ai_worker")

# ═══════════════════════════════════════════════════════════
# POMOCNÉ FUNKCE
# ═══════════════════════════════════════════════════════════

def clean_text(text: str) -> str:
    """Odstraní HTML entity a přebytečné mezery."""
    if not text:
        return ""
    # Převede &#039; na ', &amp; na & atd.
    text = html.unescape(text)
    # Odstraní případné zbytky HTML tagů
    text = re.sub(r'<[^>]+>', '', text)
    return text.strip()

async def fetch_html_content(url: str) -> str:
    """Stáhne HTML obsah stránky. Zkusí curl_cffi, pokud dostane 403."""
    if not url:
        return ""
    
    try:
        # 1. Pokus: curl_cffi (umí se tvářit jako prohlížeč)
        response = curl_requests.get(url, impersonate="chrome110", timeout=20)
        if response.status_code == 200:
            # Extrakce čistého textu pomocí trafilatura
            extracted = trafilatura.extract(
                response.text, 
                include_comments=False, 
                include_tables=True,
                favor_precision=True
            )
            if extracted:
                return clean_text(extracted)
    except Exception as e:
        log.warning(f"curl_cffi selhal pro {url}: {e}")

    # 2. Pokus: httpx (klasický request)
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code == 200:
                extracted = trafilatura.extract(
                    resp.text, 
                    include_comments=False, 
                    include_tables=True,
                    favor_precision=True
                )
                if extracted:
                    return clean_text(extracted)
    except Exception as e:
        log.warning(f"httpx selhal pro {url}: {e}")

    return ""

async def call_bert(text: str) -> dict:
    """
    Zavolá BERT server na PC (port 5002) a vrátí:
    - klasifikaci (type, score)
    - klíčová slova (keywords)
    - entity (entities)
    """
    if not text:
        return {"label": "unknown", "score": 0.0, "keywords": "[]", "entities": "[]"}
    
    # Správná adresa BERTu na PC (port 5002, ne 8000!)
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
                    result["label"] = data.get("type", "unknown")
                    result["score"] = float(data.get("score", 0.0))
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
    """Zavolá Ollamu pro vygenerování českého shrnutí."""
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
    post_id = post["id"]
    url = post["link"]
    title = post["title"]
    content = post["content"]

    log.info(f"Zpracovávám: {title[:50]}... (ID: {post_id})")

    # 1. Získáme HTML obsah (pokud ho ještě nemáme)
    if not content or len(content) < 200:
        log.info(f"  -> Stahuji HTML z {url}")
        html_content = await fetch_html_content(url)
        if html_content:
            content = html_content
            # Uložíme stažený obsah hned, aby se neztratil
            async with db_pool.acquire() as conn:
                await conn.execute(
                    "UPDATE posts SET content = $1, content_source = 'html' WHERE id = $2",
                    content, post_id
                )
        else:
            log.warning(f"  -> Nepodařilo se stáhnout HTML pro {post_id}")
            # Nemáme obsah, nemá smysl volat AI
            async with db_pool.acquire() as conn:
                await conn.execute(
                    """UPDATE posts SET pipeline_state = 'pending', 
                       pipeline_error = 'Nepodařilo se stáhnout HTML', 
                       ai_started_at = NULL WHERE id = $1""",
                    post_id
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
    log.info("Spouštím AI worker...")
    
    # Připojení k DB
    pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=5)
    
    while True:
        try:
            async with pool.acquire() as conn:
                # Vezmeme články, které čekají na zpracování (pending) nebo mají chybu
                rows = await conn.fetch(
                    """SELECT id, title, link, content, source 
                       FROM posts 
                       WHERE pipeline_state = 'pending' 
                       AND (pipeline_error IS NULL OR pipeline_error != 'Nepodařilo se stáhnout HTML')
                       AND ai_started_at IS NULL
                       ORDER BY fetched_at ASC
                       LIMIT $1""",
                    BATCH_SIZE
                )

                if not rows:
                    # Žádná práce, spíme
                    await asyncio.sleep(POLL_INTERVAL)
                    continue

                # Označíme je jako "zamčené" (ai_started_at = NOW)
                ids = [r["id"] for r in rows]
                await conn.execute(
                    "UPDATE posts SET ai_started_at = NOW() WHERE id = ANY($1::text[])",
                    ids
                )

            # Zpracujeme každý článek (sekvenčně, abychom nezahltili PC)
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
                
                # Krátká pauza mezi články, aby se PC nezahltilo
                await asyncio.sleep(2)

        except Exception as e:
            log.error(f"Hlavní smyčka selhala: {e}")
            await asyncio.sleep(10)

if __name__ == "__main__":
    asyncio.run(worker_loop())