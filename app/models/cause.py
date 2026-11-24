"""
cause.py — API pro správu kauz (JSON verze pro Vue).
"""

from datetime import datetime
from typing import List, Optional
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.models.user import get_current_user

router = APIRouter()

# ═══════════════════════════════════════════════════════════
# PYDANTIC MODELY
# ═══════════════════════════════════════════════════════════

class CauseCreate(BaseModel):
    name: str
    cont: Optional[str] = ""
    type: str = "unassigned"
    language: str = "cs-CZ"
    ai_strategy: Optional[str] = None
    keywords: Optional[str] = ""
    blacklist: Optional[str] = ""
    site_filter: Optional[str] = None
    site_exclude: Optional[str] = None
    custom_date: Optional[str] = None
    since_year: Optional[int] = 0
    min_price: float = 0.0
    max_price: float = 0.0
    models: Optional[str] = None
    use_tor: bool = False
    exclude_social: bool = True
    exclude_catalogs: bool = True

class CauseUpdate(CauseCreate):
    pass

# ═══════════════════════════════════════════════════════════
# POMOCNÉ FUNKCE
# ═══════════════════════════════════════════════════════════

def normalizuj_typ(value: Optional[str]) -> str:
    if not value:
        return "unassigned"
    value = str(value).strip().lower()
    if value in ("post", "shop", "unassigned"):
        return value
    if value == "blog":
        return "post"
    return "unassigned"

# ═══════════════════════════════════════════════════════════
# ENDPOINTY
# ═══════════════════════════════════════════════════════════

@router.get("/api/causes")
async def get_causes(request: Request, current_user = Depends(get_current_user)):
    """Výpis všech kauz přihlášeného uživatele."""
    db = request.state.db
    rows = await db.fetch(
        """
        SELECT c.*, 
               (SELECT COUNT(*) FROM cause_posts cp WHERE cp.cause_id = c.id) as total_count,
               (SELECT COUNT(*) FROM cause_posts cp 
                JOIN posts p ON cp.post_id = p.id 
                WHERE cp.cause_id = c.id AND p.status = 1) as ono_count
        FROM causes c
        WHERE c.user_id = $1
        ORDER BY c.id DESC
        """,
        current_user["id"]
    )
    return [dict(r) for r in rows]

@router.get("/api/causes/{cause_id}")
async def get_cause(cause_id: int, request: Request, current_user = Depends(get_current_user)):
    """Detail jedné kauzy."""
    db = request.state.db
    row = await db.fetchrow(
        "SELECT * FROM causes WHERE id = $1 AND user_id = $2",
        cause_id, current_user["id"]
    )
    if not row:
        raise HTTPException(status_code=404, detail="Kauza nenalezena")
    return dict(row)

@router.post("/api/causes")
async def create_cause(payload: CauseCreate, request: Request, current_user = Depends(get_current_user)):
    """Vytvoří novou kauzu."""
    db = request.state.db
    
    # Parsování Keywords z textu
    kw_match = re.search(r"(?m)^Keywords:\s*(.*)", payload.cont, re.IGNORECASE)
    extracted_keywords = kw_match.group(1).strip() if kw_match else payload.keywords
    
    new_id = await db.fetchval(
        """
        INSERT INTO causes 
        (name, cont, keywords, blacklist, language, type, 
         site_filter, site_exclude, exclude_social, exclude_catalogs,
         custom_date, since_year, min_price, max_price,
         pub, user_id, ai_strategy, models, use_tor) 
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                $11, $12, $13, $14, $15, $16, $17, $18, $19)
        RETURNING id
        """,
        payload.name,
        payload.cont,
        extracted_keywords,
        payload.blacklist,
        payload.language,
        normalizuj_typ(payload.type),
        payload.site_filter,
        payload.site_exclude,
        "1" if payload.exclude_social else "0",
        "1" if payload.exclude_catalogs else "0",
        payload.custom_date,
        payload.since_year,
        payload.min_price,
        payload.max_price,
        True,
        current_user["id"],
        payload.ai_strategy,
        payload.models,
        payload.use_tor
    )
    return {"id": new_id, "message": "Kauza vytvořena"}

@router.put("/api/causes/{cause_id}")
async def update_cause(cause_id: int, payload: CauseUpdate, request: Request, current_user = Depends(get_current_user)):
    """Aktualizuje kauzu."""
    db = request.state.db
    
    kw_match = re.search(r"(?m)^Keywords:\s*(.*)", payload.cont, re.IGNORECASE)
    extracted_keywords = kw_match.group(1).strip() if kw_match else payload.keywords
    
    await db.execute(
        """
        UPDATE causes SET 
            name=$1, cont=$2, keywords=$3, blacklist=$4, language=$5, type=$6,
            site_filter=$7, site_exclude=$8, exclude_social=$9, exclude_catalogs=$10,
            custom_date=$11, since_year=$12, min_price=$13, max_price=$14,
            ai_strategy=$15, models=$16, use_tor=$17
        WHERE id=$18 AND user_id=$19
        """,
        payload.name,
        payload.cont,
        extracted_keywords,
        payload.blacklist,
        payload.language,
        normalizuj_typ(payload.type),
        payload.site_filter,
        payload.site_exclude,
        "1" if payload.exclude_social else "0",
        "1" if payload.exclude_catalogs else "0",
        payload.custom_date,
        payload.since_year,
        payload.min_price,
        payload.max_price,
        payload.ai_strategy,
        payload.models,
        payload.use_tor,
        cause_id,
        current_user["id"]
    )
    return {"message": "Kauza aktualizována"}

@router.delete("/api/causes/{cause_id}")
async def delete_cause(cause_id: int, request: Request, current_user = Depends(get_current_user)):
    """Smaže kauzu a její vazby."""
    db = request.state.db
    
    # Smažeme vazby
    await db.execute("DELETE FROM cause_posts WHERE cause_id = $1", cause_id)
    await db.execute("DELETE FROM cause_sources WHERE cause_id = $1", cause_id)
    # Smažeme kauzu
    result = await db.execute(
        "DELETE FROM causes WHERE id = $1 AND user_id = $2",
        cause_id, current_user["id"]
    )
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Kauza nenalezena")
    return {"message": "Kauza smazána"}

@router.get("/api/causes/{cause_id}/posts")
async def get_cause_posts(cause_id: int, request: Request, current_user=Depends(get_current_user)):
    """Vrátí články přiřazené ke kauze."""
    db = request.state.db
    rows = await db.fetch("""
        SELECT p.* FROM posts p
        JOIN cause_posts cp ON p.id = cp.post_id
        WHERE cp.cause_id = $1
        ORDER BY p.fetched_at DESC
        LIMIT 100
    """, cause_id)
    return [dict(r) for r in rows]

def get_router():
    return router