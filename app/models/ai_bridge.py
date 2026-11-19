"""
ai_bridge.py — API pro komunikaci s PC (FeedHunter).
Fronta je řízena podle tx_title: prázdný = čeká, vyplněný = hotový.
"""

import os
from typing import Optional
from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter()

# Jazyky, které se NEPŘEKLÁDAJÍ
SKIP_LANGS = tuple(
    s.strip().lower()
    for s in os.environ.get("SKIP_LANGS", "cs,cz").split(",")
    if s.strip()
)

# Timeout pro zaseknuté články (v minutách)
AI_TIMEOUT_MINUTES = int(os.environ.get("AI_TIMEOUT_MINUTES", "30"))


# ═══════════════════════════════════════════════════════════
# MODELY
# ═══════════════════════════════════════════════════════════

class TranslationPayload(BaseModel):
    tx_title: Optional[str] = None
    tx_summary: Optional[str] = None
    tx_content: Optional[str] = None
    content: Optional[str] = None
    meta_description: Optional[str] = None
    meta_keywords: Optional[str] = None
    image_url: Optional[str] = None
    content_source: Optional[str] = "html"


class AIResultPayload(BaseModel):
    type: Optional[str] = None
    type_score: Optional[float] = 0.0
    type_topics: Optional[str] = None
    type_entities: Optional[str] = None
    tx_summary: Optional[str] = None
    emotion: Optional[str] = None
    plusminus: Optional[str] = None
    price: Optional[float] = 0.0
    tx_title: Optional[str] = None
    tx_content: Optional[str] = None
    tx_meta_description: Optional[str] = None
    tx_meta_keywords: Optional[str] = None


# ═══════════════════════════════════════════════════════════
# ENDPOINTY PRO PC
# ═══════════════════════════════════════════════════════════

@router.get("/api/ai/pending")
async def get_pending_for_ai(request: Request, limit: int = 1):
    """
    Vrátí články, které nemají tx_title (čekají na překlad).
    - Timeout: články, které PC vzal (ai_started_at) a nedokončil do X min,
      se vrátí do fronty (ai_started_at = NULL).
    - České články se NEPOSÍLAJÍ (jen se resetuje ai_started_at).
    """
    db = request.state.db

    # 1) Timeout – články, které PC vzal a nedokončil
    await db.execute(
        f"""
        UPDATE posts
        SET ai_started_at = NULL
        WHERE ai_started_at IS NOT NULL
          AND ai_started_at < NOW() - INTERVAL '{AI_TIMEOUT_MINUTES} minutes'
        """
    )

    # 2) České články přeskočit (nepřekládat) – necháme tx_title NULL
    await db.execute(
        """
        UPDATE posts
        SET ai_started_at = NULL
        WHERE (tx_title IS NULL OR tx_title = '')
          AND LOWER(lang) = ANY($1::text[])
        """,
        list(SKIP_LANGS),
    )

    # 3) Vyzvedneme články bez tx_title, které nejsou české
    rows = await db.fetch(
        """
        SELECT id, source, title, summary, content, lang, link
        FROM posts
        WHERE (tx_title IS NULL OR tx_title = '')
          AND (lang IS NULL OR LOWER(lang) != ALL($1::text[]))
        ORDER BY fetched_at ASC
        LIMIT $2
        """,
        list(SKIP_LANGS),
        limit,
    )

    if not rows:
        return {"items": []}

    # 4) Označíme ai_started_at = NOW() (zamčeno pro tohoto klienta)
    ids = [r["id"] for r in rows]
    await db.execute(
        """
        UPDATE posts
        SET ai_started_at = NOW()
        WHERE id = ANY($1::text[])
        """,
        ids,
    )

    return {"items": [dict(r) for r in rows]}


@router.put("/api/ai/{post_id}/translate")
async def save_translation(post_id: str, payload: TranslationPayload, request: Request):
    """Uloží přeložený titulek, summary, content a případně i stažený HTML content."""
    db = request.state.db
    await db.execute(
        """
        UPDATE posts SET
            tx_title = $1,
            tx_summary = $2,
            tx_content = COALESCE($3, tx_content),
            content = COALESCE($4, content),
            meta_description = COALESCE($5, meta_description),
            meta_keywords = COALESCE($6, meta_keywords),
            image_url = COALESCE($7, image_url),
            content_source = COALESCE($8, content_source),
            ai_started_at = NULL
        WHERE id = $9
        """,
        payload.tx_title,
        payload.tx_summary,
        payload.tx_content,
        payload.content,
        payload.meta_description,
        payload.meta_keywords,
        payload.image_url,
        payload.content_source,
        post_id,
    )
    return {"message": "Překlad a content uložen"}


@router.put("/api/ai/{post_id}/error")
async def mark_translation_error(post_id: str, request: Request):
    """Označí článek jako chybu (vymaže ai_started_at, tx_title zůstane prázdný)."""
    db = request.state.db
    await db.execute(
        """
        UPDATE posts
        SET ai_started_at = NULL
        WHERE id = $1
        """,
        post_id,
    )
    return {"message": "Článek vrácen do fronty (chyba překladu)"}


@router.put("/api/ai/{post_id}/result")
async def save_ai_result(post_id: str, payload: AIResultPayload, request: Request):
    """PC pošle finální výsledek analýzy (BERT, Ollama, atd.)."""
    db = request.state.db
    await db.execute(
        """
        UPDATE posts SET
            type = $1, type_score = $2,
            type_topics = $3, type_entities = $4,
            tx_summary = $5, emotion = $6, plusminus = $7, price = $8,
            tx_title = $9, tx_content = $10,
            tx_meta_description = $11, tx_meta_keywords = $12,
            ai_started_at = NULL
        WHERE id = $13
        """,
        payload.type, payload.type_score,
        payload.type_topics, payload.type_entities,
        payload.tx_summary, payload.emotion, payload.plusminus, payload.price,
        payload.tx_title, payload.tx_content,
        payload.tx_meta_description, payload.tx_meta_keywords,
        post_id,
    )
    return {"message": "Výsledek uložen"}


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