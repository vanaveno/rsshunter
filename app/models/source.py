"""
source.py — API pro správu zdrojů (RSS, HTML, e-shopy) v administraci.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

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
    brand_color: Optional[str] = "#06b6d4"  # <--- PŘIDÁNO


# ═══════════════════════════════════════════════════════════
# STATISTIKY — MUSÍ BÝT PRVNÍ
# ═══════════════════════════════════════════════════════════

@router.get("/api/sources/stats")
async def get_sources_stats(request: Request, current_user = Depends(get_current_user)):
    """Vrátí statistiky: celkový počet článků a počet pro každý zdroj (celkem + za 24h)."""
    db = request.state.db
    
    total_posts = await db.fetchval("SELECT COUNT(*) FROM posts")
    
    rows = await db.fetch("""
        SELECT 
            s.id, 
            s.name, 
            s.brand_color,
            COUNT(p.id) AS post_count_total,
            COUNT(p.id) FILTER (WHERE p.fetched_at > NOW() - INTERVAL '24 hours') AS post_count_24h
        FROM sources s
        LEFT JOIN posts p ON s.name = p.source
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
                "color": r["brand_color"] or "#6b7280"
            } for r in rows
        }
    }


# ═══════════════════════════════════════════════════════════
# ENDPOINTY PRO SPRÁVU ZDROJŮ
# ═══════════════════════════════════════════════════════════

@router.get("/api/sources")
async def get_sources(request: Request, current_user = Depends(get_current_user)):
    """Vrátí seznam všech zdrojů."""
    db = request.state.db
    rows = await db.fetch("SELECT * FROM sources ORDER BY name")
    return [dict(r) for r in rows]


@router.get("/api/sources/{source_id}")
async def get_source(source_id: int, request: Request, current_user = Depends(get_current_user)):
    """Vrátí detail jednoho zdroje."""
    db = request.state.db
    row = await db.fetchrow("SELECT * FROM sources WHERE id = $1", source_id)
    if not row:
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    return dict(row)


@router.post("/api/sources")
async def create_source(payload: SourceCreate, request: Request, current_user = Depends(get_current_user)):
    """Vytvoří nový zdroj."""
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
    """Aktualizuje existující zdroj."""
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
    """Smaže zdroj."""
    db = request.state.db
    result = await db.execute("DELETE FROM sources WHERE id = $1", source_id)
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Zdroj nenalezen")
    return {"message": "Zdroj smazán"}


def get_router():
    return router