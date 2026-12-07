"""
price.py — API pro historii cen produktů.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from app.models.user import get_current_user

router = APIRouter()

@router.get("/api/causes/{cause_id}/price-history")
async def get_price_history(
    cause_id: int,
    request: Request,
    product_key: str | None = None,
    days: int = 90,
    current_user=Depends(get_current_user),
):
    """
    Vrátí historii cen pro kauzu.
    - Pokud je zadán product_key, vrátí jen ten produkt.
    - Jinak vrátí všechny produkty v kauze seskupené podle product_key.
    """
    db = request.state.db
    params = [cause_id, days]
    where = "cause_id = $1 AND measured_at > NOW() - ($2 || ' days')::interval"
    if product_key:
        where += " AND product_key = $3"
        params.append(product_key)

    rows = await db.fetch(
        f"""
        SELECT product_key, source_domain, product_url,
               price, currency, availability, variant, measured_at
        FROM product_prices
        WHERE {where}
        ORDER BY product_key, measured_at ASC
        """,
        *params,
    )

    # Seskupení podle product_key
    grouped: dict[str, dict] = {}
    for r in rows:
        key = r["product_key"]
        if key not in grouped:
            grouped[key] = {
                "product_key": key,
                "source_domain": r["source_domain"],
                "product_url": r["product_url"],
                "currency": r["currency"],
                "points": [],
            }
        grouped[key]["points"].append({
            "price": float(r["price"]),
            "availability": r["availability"],
            "variant": r["variant"],
            "measured_at": r["measured_at"].isoformat(),
        })

    return list(grouped.values())


@router.get("/api/posts/{post_id}/price-history")
async def get_post_price_history(
    post_id: str,
    request: Request,
    days: int = 90,
    current_user=Depends(get_current_user),
):
    db = request.state.db
    rows = await db.fetch(
        """
        SELECT price, currency, availability, measured_at
        FROM product_prices
        WHERE post_id = $1 AND measured_at > NOW() - ($2 || ' days')::interval
        ORDER BY measured_at ASC
        """,
        post_id, days,
    )
    return [
        {
            "price": float(r["price"]),
            "currency": r["currency"],
            "availability": r["availability"],
            "measured_at": r["measured_at"].isoformat(),
        }
        for r in rows
    ]


def get_router():
    return router