"""
post.py — API pro správu článků (fronty) v administraci.
"""

import os
import asyncio
import aiohttp
import json
import random
from typing import Optional

import httpx
import trafilatura

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.models.user import get_current_user

router = APIRouter()


# ═══════════════════════════════════════════════════════════
# PYDANTIC MODELY
# ═══════════════════════════════════════════════════════════

class PostUpdateStatus(BaseModel):
    status: int

class PostLikePayload(BaseModel):
    like_status: int


# ═══════════════════════════════════════════════════════════
# ENDPOINTY
# ═══════════════════════════════════════════════════════════
@router.get("/api/posts")
async def get_posts(
    request: Request,
    limit: int = 50,
    offset: int = 0,
    status: Optional[int] = None,
    source: Optional[str] = None,
    lang: Optional[str] = None,
    category: Optional[str] = None,
    q: Optional[str] = None,
    sort_by: Optional[str] = "desc",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    like_status: Optional[int] = None,   # ← NOVÉ
    current_user=Depends(get_current_user),
):
    db = request.state.db

    conditions = []
    params = []
    idx = 1

    # 1) Základní filtr: Jen články z AKTIVNÍCH zdrojů
    conditions.append("source IN (SELECT name FROM sources WHERE is_active = TRUE)")

    if status is not None:
        conditions.append(f"status = ${idx}")
        params.append(status)
        idx += 1

    if source:
        conditions.append(f"source = ${idx}")
        params.append(source)
        idx += 1

    if lang:
        conditions.append(f"lang = ${idx}")
        params.append(lang)
        idx += 1

    if category:
        conditions.append(f"category_raw ILIKE ${idx}")
        params.append(f"%{category}%")
        idx += 1

    # NOVÉ: filtr podle hodnocení
    #   1  = 👍 líbí se
    #  -1  = 👎 nelíbí se
    #   0  = nehodnoceno (NULL nebo 0)
    if like_status is not None:
        if like_status == 0:
            conditions.append("(like_status IS NULL OR like_status = 0)")
        else:
            conditions.append(f"like_status = ${idx}")
            params.append(like_status)
            idx += 1

    # OPRAVA: ::date přetypuje string na datum přímo v SQL
    if date_from:
        conditions.append(f"COALESCE(published, fetched_at) >= ${idx}::date")
        params.append(date_from)
        idx += 1
    if date_to:
        conditions.append(
            f"COALESCE(published, fetched_at) <= ${idx}::date + interval '1 day' - interval '1 second'"
        )
        params.append(date_to)
        idx += 1

    # Hledání – ID článku + české překlady (tx_*) i originální texty
    if q and q.strip():
        q_clean = q.strip()
        conditions.append(f"""
            (
                id::text ILIKE ${idx}
                OR COALESCE(tx_title, '') ILIKE ${idx}
                OR COALESCE(tx_summary, '') ILIKE ${idx}
                OR COALESCE(tx_content, '') ILIKE ${idx}
                OR COALESCE(ai_summary, '') ILIKE ${idx}
                OR COALESCE(title, '') ILIKE ${idx}
                OR COALESCE(summary, '') ILIKE ${idx}
                OR COALESCE(content, '') ILIKE ${idx}
                OR COALESCE(author, '') ILIKE ${idx}
                OR COALESCE(meta_description, '') ILIKE ${idx}
                OR COALESCE(category_raw, '') ILIKE ${idx}
            )
        """)
        params.append(f"%{q_clean}%")
        idx += 1

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    total = await db.fetchval(f"SELECT COUNT(*) FROM posts{where}", *params)

    order = "DESC" if sort_by == "desc" else "ASC"
    query = f"""
        SELECT * FROM posts{where}
        ORDER BY COALESCE(published, fetched_at) {order}, id {order}
        LIMIT ${idx} OFFSET ${idx + 1}
    """
    rows = await db.fetch(query, *params, limit, offset)

    items = [dict(r) for r in rows]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }

# ═══════════════════════════════════════════════════════════
# POZOR: Specifické endpointy MUSÍ BÝT PŘED /{post_id}
# ═══════════════════════════════════════════════════════════

@router.get("/api/posts/langs")
async def get_post_langs(request: Request, current_user=Depends(get_current_user)):
    """Vrátí unikátní jazyky z tabulky posts, ale pouze z aktivních zdrojů."""
    db = request.state.db
    rows = await db.fetch("""
        SELECT lang, COUNT(*) as count
        FROM posts
        WHERE lang IS NOT NULL AND lang != ''
          AND source IN (SELECT name FROM sources WHERE is_active = TRUE)
        GROUP BY lang
        ORDER BY lang
    """)
    return [{"lang": r["lang"], "count": r["count"]} for r in rows]


@router.get("/api/stats/progress")
async def get_progress_stats(request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    total = await db.fetchval("SELECT COUNT(*) FROM posts")
    czech = await db.fetchval("SELECT COUNT(*) FROM posts WHERE LOWER(lang) IN ('cs', 'cz')")
    foreign_total = total - czech

    translated = await db.fetchval("""
        SELECT COUNT(*) FROM posts 
        WHERE LOWER(lang) NOT IN ('cs', 'cz')
          AND tx_title IS NOT NULL AND tx_title != ''
          AND tx_title != '[vyhozeno]' AND tx_title != '[cz]'
    """)
    remaining = await db.fetchval("""
        SELECT COUNT(*) FROM posts 
        WHERE LOWER(lang) NOT IN ('cs', 'cz')
          AND (tx_title IS NULL OR tx_title = '')
    """)

    percent_done = round((translated / foreign_total * 100), 1) if foreign_total > 0 else 100.0
    estimated_seconds = remaining * 1.2
    estimated_minutes = int(estimated_seconds / 60)
    estimated_hours = round(estimated_minutes / 60, 1)

    return {
        "total": total, "czech": czech, "foreign_total": foreign_total,
        "translated": translated, "remaining": remaining, "percent_done": percent_done,
        "estimated_minutes": estimated_minutes, "estimated_hours": estimated_hours,
    }


@router.get("/api/stats/html-progress")
async def get_html_progress_stats(request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    total = await db.fetchval("SELECT COUNT(*) FROM posts")
    with_html = await db.fetchval("""
        SELECT COUNT(*) FROM posts 
        WHERE content IS NOT NULL AND LENGTH(content) > 200 AND content_source = 'html'
    """)
    with_rss = await db.fetchval("""
        SELECT COUNT(*) FROM posts 
        WHERE (content IS NOT NULL AND LENGTH(content) <= 200)
           OR content_source = 'rss' OR content_source IS NULL
    """)
    missing = total - with_html - with_rss
    percent_done = round((with_html / total * 100), 1) if total > 0 else 100.0

    return {
        "total": total, "with_html": with_html, "with_rss": with_rss,
        "missing": missing, "percent_done": percent_done,
    }


@router.get("/api/posts/missing-content")
async def get_missing_content(request: Request, limit: int = 5):
    """Vrátí články, které nemají plný HTML content, ale POUZE z aktivních zdrojů."""
    db = request.state.db
    rows = await db.fetch(
        """
        SELECT p.id, p.link, p.title, p.source
        FROM posts p
        JOIN sources s ON p.source = s.name
        WHERE (p.content_source IS NULL OR p.content_source != 'html')
          AND p.link IS NOT NULL
          AND p.link != ''
          AND s.is_active = TRUE
          AND p.source NOT IN (SELECT name FROM sources WHERE is_active = FALSE)
        LIMIT $1
        """,
        limit,
    )
    return {"items": [dict(r) for r in rows]}

# ═══════════════════════════════════════════════════════════
# DETAIL ČLÁNKU A AKCE
# ═══════════════════════════════════════════════════════════

@router.get("/api/posts/{post_id}")
async def get_post(post_id: str, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    row = await db.fetchrow("SELECT * FROM posts WHERE id = $1", post_id)
    if not row:
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return dict(row)

@router.put("/api/posts/{post_id}/like")
async def like_post(post_id: str, payload: PostLikePayload, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db

    if payload.like_status == 1:
        priority = 1
        result = await db.execute(
            "UPDATE posts SET like_status = $1, priority = $2, disliked_at = NULL WHERE id = $3",
            payload.like_status, priority, post_id
        )
    elif payload.like_status == -1:
        priority = 0
        result = await db.execute(
            "UPDATE posts SET like_status = $1, priority = $2, disliked_at = NOW() WHERE id = $3",
            payload.like_status, priority, post_id
        )
        post = await db.fetchrow("SELECT source, title, summary, ai_summary FROM posts WHERE id = $1", post_id)
        if post:
            asyncio.create_task(learn_from_dislike(dict(post), request.app.state.pool))
    else:
        # 0 = neutrál (toggle zpět) — vymažeme i disliked_at
        priority = 2
        result = await db.execute(
            "UPDATE posts SET like_status = $1, priority = $2, disliked_at = NULL WHERE id = $3",
            payload.like_status, priority, post_id
        )

    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")

    return {"message": "Hodnocení uloženo", "like_status": payload.like_status, "priority": priority}

@router.put("/api/posts/{post_id}/content")
async def save_content(post_id: str, payload: dict, request: Request):
    db = request.state.db
    await db.execute(
        """
        UPDATE posts SET
            content = COALESCE($1, content),
            content_source = 'html',
            meta_description = COALESCE($2, meta_description),
            meta_keywords = COALESCE($3, meta_keywords),
            image_url = COALESCE($4, image_url)
        WHERE id = $5
        """,
        payload.get("content"), payload.get("meta_description"),
        payload.get("meta_keywords"), payload.get("image_url"), post_id,
    )
    return {"message": "Content uložen"}

@router.put("/api/posts/{post_id}/enqueue")
async def enqueue_post(post_id: str, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    result = await db.execute(
        """
        UPDATE posts SET tx_title = NULL, tx_summary = NULL, tx_content = NULL, ai_started_at = NULL
        WHERE id = $1
        """,
        post_id,
    )
    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return {"message": "Článek zařazen do fronty"}

@router.put("/api/posts/{post_id}/dequeue")
async def dequeue_post(post_id: str, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    result = await db.execute(
        """
        UPDATE posts SET tx_title = '[vyhozeno]', tx_summary = '[vyhozeno]', ai_started_at = NULL
        WHERE id = $1
        """,
        post_id,
    )
    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return {"message": "Článek vyhozen z fronty"}

@router.delete("/api/posts/{post_id}")
async def delete_post(post_id: str, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    result = await db.execute("DELETE FROM posts WHERE id = $1", post_id)
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return {"message": "Článek smazán"}

@router.post("/api/posts/{post_id}/fetch-content")
async def fetch_full_content(post_id: str, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    row = await db.fetchrow("SELECT link FROM posts WHERE id = $1", post_id)
    if not row:
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    url = row["link"]
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                raise HTTPException(status_code=400, detail=f"Nepodařilo se stáhnout stránku (HTTP {resp.status_code})")
        extracted = trafilatura.extract(resp.text, with_metadata=False, include_comments=False, include_tables=True)
        if not extracted:
            raise HTTPException(status_code=400, detail="Nepodařilo se extrahovat obsah")
        metadata = trafilatura.extract_metadata(resp.text)
        meta_description = metadata.description if metadata else None
        await db.execute(
            """
            UPDATE posts SET content = $1, content_source = 'html', meta_description = COALESCE($2, meta_description), fetched_at = NOW()
            WHERE id = $3
            """,
            extracted, meta_description, post_id,
        )
        return {"message": "Obsah stažen a uložen", "length": len(extracted)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba: {str(e)}")


# ═══════════════════════════════════════════════════════════
# UČENÍ Z DISLIKEŮ
# ═══════════════════════════════════════════════════════════

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://192.168.1.56:11435")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")

async def learn_from_dislike(post: dict, pool):
    """Pošle článek Ollamě, aby zjistila, co uživatele nezajímá, a uloží to jako pravidlo."""
    title = post.get("title") or ""
    summary = post.get("ai_summary") or post.get("summary") or ""
    source = post.get("source") or ""

    prompt = f"""Uživatel nechce články jako je tento:
Zdroj: {source}
Titulek: {title}
Shrnutí: {summary}

Vymysli JEDNO krátké klíčové slovo nebo frázi (max 3 slova), která tento typ článku vystihuje. 
Vrať POUZE to slovo/frázi, nic jiného. Např.: "sport", "reklama na léky", "horoskopy".
"""
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(f"{OLLAMA_URL}/api/generate", json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.3}
            }, timeout=aiohttp.ClientTimeout(total=60)) as r:
                if r.status == 200:
                    data = await r.json()
                    rule_pattern = data.get("response", "").strip().strip('"').lower()
                    
                    if rule_pattern and len(rule_pattern) < 50:
                        # Vytvoříme nové připojení z poolu
                        async with pool.acquire() as conn:
                            await conn.execute("""
                                INSERT INTO ai_rules (source_name, pattern, reason) 
                                VALUES ($1, $2, $3)
                            """, source, rule_pattern, f"Odvozeno z článku: {title[:50]}")
                            print(f"[UČENÍ] Uloženo pravidlo: '{rule_pattern}' pro zdroj {source}")
    except Exception as e:
        print(f"[UČENÍ CHYBA] {e}")

        
@router.post("/api/posts/{post_id}/chat")
async def chat_with_post(post_id: str, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    body = await request.json()
    user_message = body.get("message", "").strip()
    
    if not user_message:
        raise HTTPException(status_code=400, detail="Prázdná zpráva")
    
    # Vezmeme článek
    post = await db.fetchrow("SELECT title, ai_summary, content FROM posts WHERE id = $1", post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    
    # Sestavíme prompt
    prompt = f"""Jsi asistent, který pomáhá rozebírat novinový článek.
    
Titulek: {post['title']}
AI shrnutí: {post['ai_summary'] or ''}
Obsah: {post['content'][:2000] if post['content'] else ''}

Uživatel se ptá: {user_message}

Odpověz česky, stručně a k věci."""
    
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
    
    return {"answer": answer}

def get_router():
    return router