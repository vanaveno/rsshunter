"""
source.py — API pro správu zdrojů (RSS, HTML, e-shopy) v administraci.
"""

import os
import httpx
from typing import Optional
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
import json

from app.models.user import get_current_user

router = APIRouter()

# ═══════════════════════════════════════════════════════════
# PYDANTIC MODELY
# ═══════════════════════════════════════════════════════════

class SourceCreate(BaseModel):
    name: str
    domain: str
    base_url: Optional[str] = None
    language: str = "cs-CZ"
    
    # Selektory (BeautifulSoup)
    container_selector: Optional[str] = None
    title_selector: Optional[str] = None
    author_selector: Optional[str] = None
    origin_selector: Optional[str] = None
    date_selector: Optional[str] = None
    price_selector: Optional[str] = None
    availability_selector: Optional[str] = None
    parameters_selector: Optional[str] = None
    review_summary_selector: Optional[str] = None
    pros_cons_selector: Optional[str] = None
    
    # RSS / API
    feed_xml: Optional[str] = None
    rss_fields_wanted: Optional[str] = None
    rss_fields_ignored: Optional[str] = None
    search_url: Optional[str] = None
    json_url: Optional[str] = None
    json_config: Optional[str] = None
    
    # Metadata
    type: str = "post"
    zone: str = "cz"
    is_active: bool = True
    
    # Nová pole
    template: Optional[str] = "standard"
    allow: Optional[str] = None
    ai_strategy: Optional[str] = None
    ai_instruction: Optional[str] = None
    brand_color: Optional[str] = "#06b6d4"


# ═══════════════════════════════════════════════════════════
# STATISTIKY — MUSÍ BÝT PRVNÍ
# ═══════════════════════════════════════════════════════════

@router.get("/api/sources/stats")
async def get_sources_stats(request: Request, current_user = Depends(get_current_user)):
    """Vrátí statistiky: celkový počet článků a počet pro každý AKTIVNÍ zdroj (celkem + za 24h)."""
    db = request.state.db
    
    total_posts = await db.fetchval("SELECT COUNT(*) FROM posts")
    
    rows = await db.fetch("""
        SELECT 
            s.id, 
            s.name, 
            s.brand_color,
            COUNT(p.id) AS post_count_total,
            COUNT(p.id) FILTER (WHERE p.fetched_at > NOW() - INTERVAL '24 hours') AS post_count_24h,
            (SELECT MAX(created_at) FROM source_summaries ss WHERE ss.source_name = s.name) AS last_analysis
        FROM sources s
        LEFT JOIN posts p ON s.name = p.source
        WHERE s.is_active = TRUE
        GROUP BY s.id, s.name, s.brand_color
    """)
    
    top_source_24h = None
    if rows:
        sorted_rows = sorted(rows, key=lambda r: r["post_count_24h"] or 0, reverse=True)
        if sorted_rows[0]["post_count_24h"] > 0:
            top_source_24h = {
                "name": sorted_rows[0]["name"],
                "count": sorted_rows[0]["post_count_24h"],
                "color": sorted_rows[0]["brand_color"] or "#06b6d4"
            }
    
    return {
        "total_posts": total_posts,
        "top_source_24h": top_source_24h,
        "sources": {
            r["name"]: {
                "total": r["post_count_total"],
                "last_24h": r["post_count_24h"],
                "last_analysis": r["last_analysis"].isoformat() if r["last_analysis"] else None,
                "color": r["brand_color"] or "#6b7280"
            } for r in rows
        }
    }


# ═══════════════════════════════════════════════════════════
# ENDPOINTY PRO SPRÁVU ZDROJŮ
# ═══════════════════════════════════════════════════════════

@router.get("/api/sources")
async def get_sources(request: Request, current_user = Depends(get_current_user)):
    db = request.state.db
    rows = await db.fetch("SELECT * FROM sources ORDER BY name")
    return [dict(r) for r in rows]


@router.get("/api/sources/{source_id}")
async def get_source(source_id: int, request: Request, current_user = Depends(get_current_user)):
    db = request.state.db
    row = await db.fetchrow("SELECT * FROM sources WHERE id = $1", source_id)
    if not row:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    return dict(row)


@router.post("/api/sources")
async def create_source(payload: SourceCreate, request: Request, current_user = Depends(get_current_user)):
    db = request.state.db
    user_id = int(current_user["id"])
    
    row = await db.fetchrow("""
        INSERT INTO sources (
            name, domain, base_url, language,
            container_selector, title_selector, author_selector, origin_selector,
            date_selector, price_selector, availability_selector,
            parameters_selector, review_summary_selector, pros_cons_selector,
            feed_xml, rss_fields_wanted, rss_fields_ignored, search_url,
            json_url, json_config, type, zone, is_active, user_id,
            template, allow, ai_strategy, ai_instruction, brand_color
        ) VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
            $11, $12, $13, $14, $15, $16, $17, $18, $19, $20,
            $21, $22, $23, $24, $25, $26, $27, $28, $29
        ) RETURNING id
    """, 
        payload.name, payload.domain, payload.base_url, payload.language,
        payload.container_selector, payload.title_selector, payload.author_selector, payload.origin_selector,
        payload.date_selector, payload.price_selector, payload.availability_selector,
        payload.parameters_selector, payload.review_summary_selector, payload.pros_cons_selector,
        payload.feed_xml, payload.rss_fields_wanted, payload.rss_fields_ignored, payload.search_url,
        payload.json_url, payload.json_config, payload.type, payload.zone, payload.is_active, user_id,
        payload.template, payload.allow, payload.ai_strategy, payload.ai_instruction,
        payload.brand_color
    )
    return {"message": "Zdroj vytvořen", "id": row["id"]}


@router.put("/api/sources/{source_id}")
async def update_source(source_id: int, payload: SourceCreate, request: Request, current_user = Depends(get_current_user)):
    db = request.state.db
    
    result = await db.execute("""
        UPDATE sources SET
            name = $1, domain = $2, base_url = $3, language = $4,
            container_selector = $5, title_selector = $6, author_selector = $7, origin_selector = $8,
            date_selector = $9, price_selector = $10, availability_selector = $11,
            parameters_selector = $12, review_summary_selector = $13, pros_cons_selector = $14,
            feed_xml = $15, rss_fields_wanted = $16, rss_fields_ignored = $17, search_url = $18,
            json_url = $19, json_config = $20, type = $21, zone = $22, is_active = $23,
            template = $24, allow = $25, ai_strategy = $26, ai_instruction = $27,
            brand_color = $28
        WHERE id = $29
    """, 
        payload.name, payload.domain, payload.base_url, payload.language,
        payload.container_selector, payload.title_selector, payload.author_selector, payload.origin_selector,
        payload.date_selector, payload.price_selector, payload.availability_selector,
        payload.parameters_selector, payload.review_summary_selector, payload.pros_cons_selector,
        payload.feed_xml, payload.rss_fields_wanted, payload.rss_fields_ignored, payload.search_url,
        payload.json_url, payload.json_config, payload.type, payload.zone, payload.is_active,
        payload.template, payload.allow, payload.ai_strategy, payload.ai_instruction,
        payload.brand_color,
        source_id
    )
    
    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    return {"message": "Zdroj aktualizován"}


@router.delete("/api/sources/{source_id}")
async def delete_source(source_id: int, request: Request, current_user = Depends(get_current_user)):
    db = request.state.db
    
    # 1. Získáme název zdroje (potřebujeme ho pro smazání článků)
    source = await db.fetchrow("SELECT name FROM sources WHERE id = $1", source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    source_name = source["name"]
    
    # 2. Smažeme všechny články z tohoto zdroje
    await db.execute("DELETE FROM posts WHERE source = $1", source_name)
    
    # 3. Smažeme všechny analýzy (source_summaries)
    await db.execute("DELETE FROM source_summaries WHERE source_name = $1", source_name)
    
    # 4. Smažeme historii chatu
    await db.execute("DELETE FROM chat_history WHERE source_id = $1", source_id)
    
    # 5. Smažeme samotný zdroj
    await db.execute("DELETE FROM sources WHERE id = $1", source_id)
    
    return {"message": f"Zdroj '{source_name}' a všechny jeho články byly smazány."}

# ═══════════════════════════════════════════════════════════
# ANALÝZA 24H PŘES OLLAMU
# ═══════════════════════════════════════════════════════════

@router.post("/api/sources/{source_id}/analyze-24h")
async def analyze_source_24h(source_id: int, request: Request, current_user=Depends(get_current_user)):
    """
    Analyzuje články za posledních 24 hodin pro daný zdroj a vygeneruje souhrn přes Ollamu.
    """
    db = request.state.db
    
    # 1. Získáme info o zdroji
    source = await db.fetchrow("SELECT name FROM sources WHERE id = $1", source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    source_name = source["name"]
    
    # 2. Vezmeme články za 24h (včetně odkazu link!)
    rows = await db.fetch("""
        SELECT title, tx_title, ai_summary, summary, link
        FROM posts
        WHERE source = $1
          AND COALESCE(published, fetched_at) > NOW() - INTERVAL '24 hours'
        ORDER BY COALESCE(published, fetched_at) DESC
        LIMIT 50
    """, source_name)
    
    if not rows:
        raise HTTPException(status_code=400, detail="Žádné články za posledních 24 hodin")
    
    # 3. Sestavíme text pro Ollamu (včetně odkazů)
    text = "\n".join([
        f"- {r['tx_title'] or r['title']}: {r['ai_summary'] or r['summary'] or ''} (odkaz: {r['link']})"
        for r in rows
    ])
    
    # 4. Zavoláme Ollamu
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://192.168.1.56:11435")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")
    
    prompt = f"""Jsi novinářský analytik. Napiš stručný přehled toho, co se za posledních 24 hodin objevilo ve zdroji {source_name}. Zaměř se na hlavní témata, tón a důležité události.

DŮLEŽITÉ: Odpověz POUZE v českém jazyce, bez ohledu na jazyk původních článků!

Články:
{text}

Přehled:"""
    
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
                summary = data.get("response", "").strip()
            else:
                raise HTTPException(status_code=500, detail=f"Ollama vrátila HTTP {resp.status_code}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba při volání Ollamy: {str(e)}")
    
    # 5. Uložíme do DB
    now = datetime.now(timezone.utc)
    start = now - timedelta(hours=24)
    
    await db.execute("""
        INSERT INTO source_summaries (source_name, summary, article_count, time_range_start, time_range_end, user_id)
        VALUES ($1, $2, $3, $4, $5, $6)
    """, source_name, summary, len(rows), start, now, current_user["id"])
    
    return {
        "source": source_name,
        "article_count": len(rows),
        "summary": summary,
        "time_range_start": start.isoformat(),
        "time_range_end": now.isoformat()
    }

@router.post("/api/sources/{source_id}/analyze")
async def analyze_source(source_id: int, request: Request, current_user=Depends(get_current_user)):
    """
    Analyzuje články za dané období (v hodinách) a vygeneruje souhrn.
    Při období delším než 24 hodin se zaměřuje na souvislosti, vznik nových kauz a vývoj/pokračování existujících kauz.
    Ke každému bodu či kauze důsledně přikládá zdrojové odkazy.
    """
    db = request.state.db
    body = await request.json()
    hours = int(body.get("hours", 24))  # Výchozí 24 hodin

    source = await db.fetchrow("SELECT name FROM sources WHERE id = $1", source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    source_name = source["name"]

    is_long_period = hours > 24
    limit_count = 150 if is_long_period else 100

    # Vezmeme články za dané období (včetně data pro sledování časového vývoje kauz)
    rows = await db.fetch("""
        SELECT title, tx_title, ai_summary, summary, link,
               COALESCE(published, fetched_at) AS event_time
        FROM posts
        WHERE source = $1
          AND COALESCE(published, fetched_at) > NOW() - INTERVAL '1 hour' * $2
        ORDER BY COALESCE(published, fetched_at) DESC
        LIMIT $3
    """, source_name, hours, limit_count)

    if not rows:
        raise HTTPException(status_code=400, detail="Žádné články za dané období")

    if is_long_period:
        text = "\n".join([
            f"- [{r['event_time'].strftime('%Y-%m-%d %H:%M') if r['event_time'] else 'bez data'}] "
            f"{r['tx_title'] or r['title']}: {r['ai_summary'] or r['summary'] or ''} (odkaz: {r['link']})"
            for r in rows
        ])
    else:
        text = "\n".join([
            f"- {r['tx_title'] or r['title']}: {r['ai_summary'] or r['summary'] or ''} (odkaz: {r['link']})"
            for r in rows
        ])

    period_name = "24 hodin" if hours == 24 else f"{hours // 24} dní" if hours % 24 == 0 else f"{hours} hodin"

    if is_long_period:
        prompt = f"""Jsi investigativní novinářský analytik. Analyzuj články za posledních {period_name} ze zdroje {source_name}.
Zaměř se především na:
1. Souvislosti mezi články a opakující se motivy v čase.
2. Začínající / nově se rýsující kauzy (první náznaky, nové problémy, spory nebo podezření).
3. Pokračující / rozvíjející se kauzy (jak se téma posunulo, eskalovalo nebo změnilo v průběhu období).
4. Stručné shrnutí hlavních témat a tónu zdroje.

Jasně odliš, co vypadá jako NOVĚ ZAČÍNAJÍCÍ kauza a co jako POKRAČUJÍCÍ kauza, a uveď konkrétní souvislosti mezi událostmi.

PRAVIDLA PRO ODKAZY (POVINNÉ):
- Ke KAŽDÉMU bodu, události nebo kauze VŽDY uveď relevantní přesnou URL adresu ze vstupních dat (např. na konci bodu ve formátu: (odkaz: https://...)).
- Pokud kauza spojuje více článků, uveď 1 až 3 nejrelevantnější odkazy ze vstupu.
- Používej výhradně přesné URL adresy uvedené v seznamu článků níže, nikdy si odkazy nevymýšlej ani je nezkracuj.

DŮLEŽITÉ: Odpověz POUZE v českém jazyce, bez ohledu na jazyk původních článků!

Články:
{text}

Analýza souvislostí a kauz:"""
    else:
        prompt = f"""Jsi novinářský analytik. Napiš stručný přehled toho, co se za posledních {period_name} objevilo ve zdroji {source_name}. Zaměř se na hlavní témata, tón a důležité události.

PRAVIDLA PRO ODKAZY (POVINNÉ):
- Ke KAŽDÉMU bodu nebo zmíněné události VŽDY uveď její přesnou URL adresu ze vstupních dat (např. na konci bodu ve formátu: (odkaz: https://...)).
- Používej výhradně přesné URL adresy uvedené v seznamu článků níže, nikdy si odkazy nevymýšlej ani je nezkracuj.

DŮLEŽITÉ: Odpověz POUZE v českém jazyce, bez ohledu na jazyk původních článků!

Články:
{text}

Přehled:"""

    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://192.168.1.56:11435")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0.3}}
            )
            if resp.status_code == 200:
                data = resp.json()
                summary = data.get("response", "").strip()
            else:
                raise HTTPException(status_code=500, detail=f"Ollama HTTP {resp.status_code}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba Ollamy: {str(e)}")

    now = datetime.now(timezone.utc)
    start = now - timedelta(hours=hours)

    await db.execute("""
        INSERT INTO source_summaries (source_name, summary, article_count, time_range_start, time_range_end, user_id, period_hours)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
    """, source_name, summary, len(rows), start, now, current_user["id"], hours)

    return {
        "source": source_name,
        "article_count": len(rows),
        "summary": summary,
        "hours": hours,
        "time_range_start": start.isoformat(),
        "time_range_end": now.isoformat()
    }


@router.get("/api/sources/{source_id}/summaries")
async def get_source_summaries(source_id: int, request: Request, current_user=Depends(get_current_user)):
    """Vrátí historii souhrnů pro daný zdroj."""
    db = request.state.db
    source = await db.fetchrow("SELECT name FROM sources WHERE id = $1", source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    
    rows = await db.fetch("""
        SELECT id, summary, article_count, time_range_start, time_range_end, created_at, period_hours
        FROM source_summaries
        WHERE source_name = $1 AND user_id = $2
        ORDER BY created_at DESC
        LIMIT 10
    """, source["name"], current_user["id"])
    
    return [dict(r) for r in rows]

@router.delete("/api/sources/{source_id}/summaries/{summary_id}")
async def delete_summary(source_id: int, summary_id: int, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    result = await db.execute(
        """
        DELETE FROM source_summaries 
        WHERE id = $1 
          AND source_name = (SELECT name FROM sources WHERE id = $2) 
          AND user_id = $3
        """,
        summary_id, source_id, current_user["id"]
    )
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Analýza nenalezena")
    return {"message": "Analýza smazána"}

@router.post("/api/sources/{source_id}/summaries/{summary_id}/chat")
async def chat_with_summary(source_id: int, summary_id: int, request: Request, current_user=Depends(get_current_user)):
    """
    Chat s Ollamou nad konkrétní analýzou.
    """
    db = request.state.db
    body = await request.json()
    user_message = body.get("message", "").strip()
    
    if not user_message:
        raise HTTPException(status_code=400, detail="Prázdná zpráva")
    
    # Ověříme, že analýza patří zdroji a uživateli
    summary = await db.fetchrow(
        "SELECT summary FROM source_summaries WHERE id = $1 AND source_name = (SELECT name FROM sources WHERE id = $2) AND user_id = $3",
        summary_id, source_id, current_user["id"]
    )
    if not summary:
        raise HTTPException(status_code=404, detail="Analýza nenalezena")
    
    # Sestavíme prompt
    prompt = f"""Jsi asistent, který pomáhá rozebírat novinářskou analýzu. 
                Zde je analýza:
                {summary['summary']}

                Uživatel se ptá: {user_message}

                Odpověz česky, stručně a k věci. Pokud se ptá na konkrétní bod, cituj ho."""
    
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://192.168.1.56:11435")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")
    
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
                answer = data.get("response", "").strip()
            else:
                raise HTTPException(status_code=500, detail=f"Ollama vrátila HTTP {resp.status_code}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba při volání Ollamy: {str(e)}")
    
    return {"answer": answer}    

@router.post("/api/sources/{source_id}/chat")
async def chat_with_source(source_id: int, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    body = await request.json()
    user_message = body.get("message", "").strip()
    summary_id = body.get("summary_id")
    
    if not user_message:
        raise HTTPException(status_code=400, detail="Prázdná zpráva")

    source = await db.fetchrow("SELECT name FROM sources WHERE id = $1", source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    source_name = source["name"]

    # Uložíme zprávu od uživatele
    await db.execute(
        "INSERT INTO chat_history (source_id, user_id, role, message) VALUES ($1, $2, $3, $4)",
        source_id, current_user["id"], "user", user_message
    )

    # Historie chatu
    history = await db.fetch("""
        SELECT role, message FROM chat_history
        WHERE source_id = $1 AND user_id = $2
        ORDER BY created_at DESC LIMIT 10
    """, source_id, current_user["id"])
    history_text = "\n".join([f"{h['role']}: {h['message']}" for h in reversed(history)])

    # Vezmeme články (abychom měli odkazy)
    articles = await db.fetch("""
        SELECT title, tx_title, ai_summary, summary, link
        FROM posts
        WHERE source = $1 AND COALESCE(published, fetched_at) > NOW() - INTERVAL '24 hours'
        ORDER BY COALESCE(published, fetched_at) DESC LIMIT 15
    """, source_name)
    
    # Vytvoříme mapu odkazů pro Ollamu
    links_context = ""
    for i, a in enumerate(articles, 1):
        title = a['tx_title'] or a['title']
        links_context += f"[LINK_{i}] {title} -> {a['link']}\n"

    # Analýza
    if summary_id:
        summary = await db.fetchrow("SELECT summary FROM source_summaries WHERE id = $1", summary_id)
    else:
        summary = await db.fetchrow("""
            SELECT summary FROM source_summaries
            WHERE source_name = $1 AND user_id = $2
            ORDER BY created_at DESC LIMIT 1
        """, source_name, current_user["id"])

    context = f"Analýza zdroje:\n{summary['summary']}\n\n" if summary else ""

    prompt = f"""Jsi asistent pro analýzu médií. Uživatel se ptá na zdroj {source_name}.
{context}
Zde jsou dostupné články a jejich ID:
{links_context}

Historie konverzace:
{history_text}

Uživatel: {user_message}
Odpověz česky, stručně a k věci. Pokud chce uživatel odkaz na článek, použij formát [LINK_1], [LINK_2] atd. NIKDY nevypisuj celou URL adresu."""

    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://192.168.1.56:11435")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0.3}}
            )
            if resp.status_code == 200:
                data = resp.json()
                answer = data.get("response", "").strip()
            else:
                raise HTTPException(status_code=500, detail=f"Ollama HTTP {resp.status_code}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba Ollama: {str(e)}")

    # Uložíme odpověď
    await db.execute(
        "INSERT INTO chat_history (source_id, user_id, role, message) VALUES ($1, $2, $3, $4)",
        source_id, current_user["id"], "ai", answer
    )

    return {"answer": answer}

@router.get("/api/sources/{source_id}/articles")
async def get_source_articles(source_id: int, request: Request, limit: int = 15, current_user=Depends(get_current_user)):
    """Vrátí nejnovější články pro daný zdroj (pro chat)."""
    db = request.state.db
    source = await db.fetchrow("SELECT name FROM sources WHERE id = $1", source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    
    rows = await db.fetch("""
        SELECT id, title, tx_title, link FROM posts
        WHERE source = $1
        ORDER BY COALESCE(published, fetched_at) DESC
        LIMIT $2
    """, source["name"], limit)
    return [dict(r) for r in rows]

@router.get("/api/sources/{source_id}/chat/history")
async def get_chat_history(source_id: int, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    rows = await db.fetch("""
        SELECT role, message, created_at FROM chat_history
        WHERE source_id = $1 AND user_id = $2
        ORDER BY created_at ASC
        LIMIT 100
    """, source_id, current_user["id"])
    return [dict(r) for r in rows]

@router.delete("/api/sources/{source_id}/chat/history")
async def delete_chat_history(source_id: int, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    await db.execute(
        "DELETE FROM chat_history WHERE source_id = $1 AND user_id = $2",
        source_id, current_user["id"]
    )
    return {"message": "Historie chatu smazána"}

@router.post("/api/sources/{source_id}/suggest-strategy")
async def suggest_strategy(source_id: int, request: Request, current_user=Depends(get_current_user)):
    """
    Nechá AI navrhnout strategii pro daný zdroj (co sledovat, čemu se vyhnout).
    """
    db = request.state.db
    body = await request.json()
    user_instruction = body.get("instruction", "").strip()

    source = await db.fetchrow("SELECT name, ai_strategy, ai_instruction FROM sources WHERE id = $1", source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    source_name = source["name"]

    # Vezmeme poslední analýzu a nějaké články
    last_summary = await db.fetchrow("""
        SELECT summary FROM source_summaries
        WHERE source_name = $1 AND user_id = $2
        ORDER BY created_at DESC LIMIT 1
    """, source_name, current_user["id"])

    articles = await db.fetch("""
        SELECT title, ai_summary FROM posts
        WHERE source = $1 AND COALESCE(published, fetched_at) > NOW() - INTERVAL '24 hours'
        LIMIT 10
    """, source_name)

    articles_text = "\n".join([f"- {a['title']}: {a['ai_summary'] or ''}" for a in articles])

    prompt = f"""Jsi stratég pro sběr a analýzu zpráv z médií. Uživatel chce strategii pro zdroj {source_name}.

Poslední analýza:
{last_summary['summary'] if last_summary else 'Žádná'}

Nedávné články:
{articles_text}

Uživatelův pokyn: {user_instruction or 'Navrhni strategii, co sledovat a čemu se vyhnout.'}

Napiš strategii v bodech (max 5 bodů), česky."""

    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://192.168.1.56:11435")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0.3}}
            )
            if resp.status_code == 200:
                data = resp.json()
                strategy = data.get("response", "").strip()
            else:
                raise HTTPException(status_code=500, detail=f"Ollama HTTP {resp.status_code}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba Ollama: {str(e)}")

    # Uložíme do sources (ai_strategy)
    await db.execute(
        "UPDATE sources SET ai_strategy = $1 WHERE id = $2",
        strategy, source_id
    )

    return {"strategy": strategy}

@router.post("/api/sources/{source_id}/summaries/{summary_id}/feedback")
async def save_feedback(source_id: int, summary_id: int, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    body = await request.json()
    point_index = body.get("point_index")
    feedback = body.get("feedback")
    point_text = body.get("point_text", "")
    
    if point_index is None or feedback not in (1, -1):
        raise HTTPException(status_code=400, detail="Neplatná data")
    
    summary = await db.fetchrow(
        "SELECT id, source_name, feedback FROM source_summaries WHERE id = $1 AND source_name = (SELECT name FROM sources WHERE id = $2) AND user_id = $3",
        summary_id, source_id, current_user["id"]
    )
    if not summary:
        raise HTTPException(status_code=404, detail="Analýza nenalezena")
    
    source_name = summary["source_name"]
    
    # OPRAVA: Načteme feedback a převedeme ho na dict, pokud je to string
    current_feedback = summary["feedback"]
    if isinstance(current_feedback, str):
        try:
            current_feedback = json.loads(current_feedback)
        except json.JSONDecodeError:
            current_feedback = {}
    elif current_feedback is None:
        current_feedback = {}
    
    # Teď je to dict, můžeme přiřadit
    current_feedback[str(point_index)] = feedback
    
    await db.execute(
        "UPDATE source_summaries SET feedback = $1::jsonb WHERE id = $2",
        json.dumps(current_feedback), summary_id
    )
    
    # Vytvoření pravidla pro "nezajímá"
    if feedback == -1 and point_text:
        pattern = point_text.split(':')[0].strip()
        if pattern:
            await db.execute(
                "INSERT INTO ai_rules (source_name, pattern, reason) VALUES ($1, $2, $3)",
                source_name, pattern, f"Uživatel označil jako nezajímavé: {point_text[:100]}"
            )
            return {"message": "Feedback uložen a pravidlo vytvořeno", "rule": pattern}
    
    return {"message": "Feedback uložen"}

def get_router():
    return router