"""
post.py — API pro správu článků (fronty) v administraci.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.models.user import get_current_user

import httpx
import trafilatura

router = APIRouter()


# ═══════════════════════════════════════════════════════════
# PYDANTIC MODELY
# ═══════════════════════════════════════════════════════════

class PostUpdateStatus(BaseModel):
    status: int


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
    current_user=Depends(get_current_user),
):
    """
    Seznam článků s filtrováním a fulltextovým vyhledáváním.
    Neobsahuje skrytí českých článků – zobrazují se všechny.
    """
    db = request.state.db

    conditions = []
    params = []
    idx = 1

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

    # Hledání – BEZ parametrů, přímo v SQL (escapováno)
    if q:
        safe_q = q.replace("'", "''")
        search_sql = f"""
            (
                COALESCE(title, '') ILIKE '%{safe_q}%'
                OR COALESCE(summary, '') ILIKE '%{safe_q}%'
                OR COALESCE(tx_title, '') ILIKE '%{safe_q}%'
                OR COALESCE(tx_summary, '') ILIKE '%{safe_q}%'
                OR COALESCE(author, '') ILIKE '%{safe_q}%'
                OR COALESCE(meta_description, '') ILIKE '%{safe_q}%'
                OR COALESCE(category_raw, '') ILIKE '%{safe_q}%'
            )
        """
        conditions.append(search_sql)

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""

    query = (
        f"SELECT * FROM posts{where} "
        f"ORDER BY fetched_at DESC "
        f"LIMIT ${idx} OFFSET ${idx + 1}"
    )
    rows = await db.fetch(query, *params, limit, offset)

    total = await db.fetchval(f"SELECT COUNT(*) FROM posts{where}", *params)

    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


# ═══════════════════════════════════════════════════════════
# POZOR: Specifické endpointy MUSÍ BÝT PŘED /{post_id}
# ═══════════════════════════════════════════════════════════

@router.get("/api/posts/langs")
async def get_post_langs(request: Request, current_user=Depends(get_current_user)):
    """Vrátí unikátní jazyky z tabulky posts (pro filtr)."""
    db = request.state.db
    rows = await db.fetch("""
        SELECT lang, COUNT(*) as count
        FROM posts
        WHERE lang IS NOT NULL AND lang != ''
        GROUP BY lang
        ORDER BY lang
    """)
    return [{"lang": r["lang"], "count": r["count"]} for r in rows]


@router.get("/api/stats/progress")
async def get_progress_stats(request: Request, current_user=Depends(get_current_user)):
    """Vrátí přehled o průběhu překladu podle tx_title."""
    db = request.state.db

    total = await db.fetchval("SELECT COUNT(*) FROM posts")

    czech = await db.fetchval("""
        SELECT COUNT(*) FROM posts 
        WHERE LOWER(lang) IN ('cs', 'cz')
    """)

    foreign_total = total - czech

    translated = await db.fetchval("""
        SELECT COUNT(*) FROM posts 
        WHERE LOWER(lang) NOT IN ('cs', 'cz')
          AND tx_title IS NOT NULL
          AND tx_title != ''
          AND tx_title != '[vyhozeno]'
          AND tx_title != '[cz]'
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
        "total": total,
        "czech": czech,
        "foreign_total": foreign_total,
        "translated": translated,
        "remaining": remaining,
        "percent_done": percent_done,
        "estimated_minutes": estimated_minutes,
        "estimated_hours": estimated_hours,
    }


@router.get("/api/stats/html-progress")
async def get_html_progress_stats(request: Request, current_user=Depends(get_current_user)):
    """Vrátí přehled o tom, kolik článků má a nemá stažený HTML content."""
    db = request.state.db

    total = await db.fetchval("SELECT COUNT(*) FROM posts")

    with_html = await db.fetchval("""
        SELECT COUNT(*) FROM posts 
        WHERE content IS NOT NULL 
          AND LENGTH(content) > 200 
          AND content_source = 'html'
    """)

    with_rss = await db.fetchval("""
        SELECT COUNT(*) FROM posts 
        WHERE (content IS NOT NULL AND LENGTH(content) <= 200)
           OR content_source = 'rss'
           OR content_source IS NULL
    """)

    missing = total - with_html - with_rss
    percent_done = round((with_html / total * 100), 1) if total > 0 else 100.0

    return {
        "total": total,
        "with_html": with_html,
        "with_rss": with_rss,
        "missing": missing,
        "percent_done": percent_done,
    }


@router.get("/api/posts/missing-content")
async def get_missing_content(request: Request, limit: int = 5):
    """Vrátí články, které nemají plný HTML content (bez ohledu na délku RSS)."""
    db = request.state.db
    rows = await db.fetch(
        """
        SELECT p.id, p.link, p.title 
        FROM posts p
        JOIN sources s ON p.source = s.name
        WHERE (p.content_source IS NULL OR p.content_source != 'html')
          AND p.link IS NOT NULL
          AND p.link != ''
          AND s.is_active = TRUE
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


@router.put("/api/posts/{post_id}/content")
async def save_content(post_id: str, payload: dict, request: Request):
    """Uloží content, meta a obrázek z PC."""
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
        payload.get("content"),
        payload.get("meta_description"),
        payload.get("meta_keywords"),
        payload.get("image_url"),
        post_id,
    )
    return {"message": "Content uložen"}


@router.put("/api/posts/{post_id}/enqueue")
async def enqueue_post(post_id: str, request: Request, current_user=Depends(get_current_user)):
    """Zařadí článek do fronty – vymaže tx_title, tx_summary a ai_started_at."""
    db = request.state.db
    result = await db.execute(
        """
        UPDATE posts
        SET tx_title = NULL,
            tx_summary = NULL,
            tx_content = NULL,
            ai_started_at = NULL
        WHERE id = $1
        """,
        post_id,
    )
    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return {"message": "Článek zařazen do fronty"}


@router.put("/api/posts/{post_id}/dequeue")
async def dequeue_post(post_id: str, request: Request, current_user=Depends(get_current_user)):
    """Vyhodí článek z fronty – nastaví tx_title na '[vyhozeno]'."""
    db = request.state.db
    result = await db.execute(
        """
        UPDATE posts
        SET tx_title = '[vyhozeno]',
            tx_summary = '[vyhozeno]',
            ai_started_at = NULL
        WHERE id = $1
        """,
        post_id,
    )
    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return {"message": "Článek vyhozen z fronty"}


@router.put("/api/posts/{post_id}/status")
async def update_post_status(
    post_id: str,
    payload: PostUpdateStatus,
    request: Request,
    current_user=Depends(get_current_user),
):
    db = request.state.db
    result = await db.execute(
        "UPDATE posts SET status = $1 WHERE id = $2", payload.status, post_id
    )
    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return {"message": "Status aktualizován", "status": payload.status}


@router.delete("/api/posts/{post_id}")
async def delete_post(post_id: str, request: Request, current_user=Depends(get_current_user)):
    db = request.state.db
    result = await db.execute("DELETE FROM posts WHERE id = $1", post_id)
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return {"message": "Článek smazán"}


@router.post("/api/posts/{post_id}/fetch-content")
async def fetch_full_content(post_id: str, request: Request, current_user=Depends(get_current_user)):
    """Stáhne plný obsah článku z URL a uloží ho do DB (včetně metadat)."""
    db = request.state.db

    row = await db.fetchrow("SELECT link FROM posts WHERE id = $1", post_id)
    if not row:
        raise HTTPException(status_code=404, detail="Článek nenalezen")

    url = row["link"]

    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                raise HTTPException(
                    status_code=400,
                    detail=f"Nepodařilo se stáhnout stránku (HTTP {resp.status_code})",
                )

        extracted = trafilatura.extract(
            resp.text,
            with_metadata=False,
            include_comments=False,
            include_tables=True,
        )
        if not extracted:
            raise HTTPException(status_code=400, detail="Nepodařilo se extrahovat obsah")

        metadata = trafilatura.extract_metadata(resp.text)
        meta_description = metadata.description if metadata else None

        await db.execute(
            """
            UPDATE posts
            SET content = $1,
                content_source = 'html',
                meta_description = COALESCE($2, meta_description),
                fetched_at = NOW()
            WHERE id = $3
            """,
            extracted,
            meta_description,
            post_id,
        )

        return {"message": "Obsah stažen a uložen", "length": len(extracted)}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba: {str(e)}")


@router.put("/api/posts/{post_id}/reset-status")
async def reset_post_status(post_id: str, request: Request, current_user=Depends(get_current_user)):
    """Vrátí článek do stavu 0 (nový) pro opětovné zpracování."""
    db = request.state.db
    result = await db.execute("UPDATE posts SET status = 0 WHERE id = $1", post_id)
    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Článek nenalezen")
    return {"message": "Status vrácen na 0"}


def get_router():
    return router