import os
from contextlib import asynccontextmanager

import asyncpg
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Importy routerů
from app.models.user import get_router as user_router
from app.models.post import get_router as post_router
from app.models.source import get_router as source_router
from app.models.cause import get_router as cause_router
from app.models.ai_bridge import get_router as ai_router
from app.models.hunter_api import get_router as hunter_router
from app.models.price import get_router as price_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start a stop aplikace – vytvoří a zavře DB pool."""
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError("Chybí DATABASE_URL v prostředí")

    app.state.pool = await asyncpg.create_pool(
        dsn=dsn,
        min_size=2,
        max_size=10,
        command_timeout=30,  # zombie spojení se po 30 s uvolní
    )
    print("[DB] pool vytvořen")
    yield
    await app.state.pool.close()
    print("[DB] pool zavřen")


app = FastAPI(title="rssHunter API", lifespan=lifespan)

# CORS – pro vývoj. V produkci doporučuji omezit na konkrétní originy.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,  # kombinace "*" + credentials je neplatná
    allow_methods=["*"],
    allow_headers=["*"],
)


# ═══════════════════════════════════════════════════════════
# STATICKÉ SOUBORY – MUSÍ BÝT PŘED CATCH-ALL!
# ═══════════════════════════════════════════════════════════
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
STATIC_DIR_REAL = os.path.realpath(STATIC_DIR)

# Statické soubory (CSS, JS, obrázky) – mount PŘED catch-all
if os.path.exists(os.path.join(STATIC_DIR, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(STATIC_DIR, "assets")), name="assets")


# Middleware pro DB připojení – jen pro /api/ cesty
@app.middleware("http")
async def db_middleware(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        # Statické soubory, Vue, health check – bez DB spojení
        return await call_next(request)

    async with request.app.state.pool.acquire() as conn:
        request.state.db = conn
        return await call_next(request)


# Připojení všech routerů (API)
app.include_router(ai_router())
app.include_router(cause_router())
app.include_router(source_router())
app.include_router(post_router())
app.include_router(user_router())
app.include_router(hunter_router())
app.include_router(price_router())


@app.get("/health")
async def health():
    return {"status": "ok"}


# ═══════════════════════════════════════════════════════════
# CATCH-ALL PRO VUE (až na konci!)
# ═══════════════════════════════════════════════════════════

@app.get("/{full_path:path}")
async def serve_vue(full_path: str):
    # API cesty – vrať 404 správně
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")

    # Path-traversal ochrana
    file_path = os.path.realpath(os.path.join(STATIC_DIR, full_path))
    if not file_path.startswith(STATIC_DIR_REAL):
        raise HTTPException(status_code=404, detail="Not found")

    if os.path.isfile(file_path):
        return FileResponse(file_path)

    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)

    raise HTTPException(
        status_code=404,
        detail="Vue frontend nebyl nalezen. Ujisti se, že je zbuilděný.",
    )