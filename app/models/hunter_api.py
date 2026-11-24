"""
hunter_api.py — API router pro spouštění procesů (hunter, ai_worker) z administrace.
"""
import os
import subprocess
from fastapi import APIRouter, Depends, HTTPException, Request

from app.models.user import get_current_user

router = APIRouter()

RSSHUNTER_DIR = "/mnt/ssd_data/docker/rssHunter"
PYTHON_BIN = os.path.join(RSSHUNTER_DIR, "venv", "bin", "python")


@router.post("/api/control/start-all")
async def start_all(request: Request, current_user=Depends(get_current_user)):
    """Spustí hunter.py a ai_worker.py na pozadí."""
    try:
        # Spustí hunter.py
        subprocess.Popen(
            f"cd {RSSHUNTER_DIR} && nohup {PYTHON_BIN} hunter.py > hunter.log 2>&1 &",
            shell=True,
            preexec_fn=os.setpgrp
        )
        # Spustí ai_worker.py
        subprocess.Popen(
            f"cd {RSSHUNTER_DIR} && nohup {PYTHON_BIN} ai_worker.py > ai_worker.log 2>&1 &",
            shell=True,
            preexec_fn=os.setpgrp
        )
        return {"message": "Spuštěno: hunter.py a ai_worker.py"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba: {str(e)}")


@router.post("/api/control/start-hunter")
async def start_hunter(request: Request, current_user=Depends(get_current_user)):
    """Spustí jen hunter.py."""
    try:
        subprocess.Popen(
            f"cd {RSSHUNTER_DIR} && nohup {PYTHON_BIN} hunter.py > hunter.log 2>&1 &",
            shell=True,
            preexec_fn=os.setpgrp
        )
        return {"message": "Spuštěn hunter.py"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba: {str(e)}")


@router.post("/api/control/start-ai-worker")
async def start_ai_worker(request: Request, current_user=Depends(get_current_user)):
    """Spustí jen ai_worker.py."""
    try:
        subprocess.Popen(
            f"cd {RSSHUNTER_DIR} && nohup {PYTHON_BIN} ai_worker.py > ai_worker.log 2>&1 &",
            shell=True,
            preexec_fn=os.setpgrp
        )
        return {"message": "Spuštěn ai_worker.py"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba: {str(e)}")

@router.post("/api/hunter/run")
async def run_hunter_all(request: Request, current_user=Depends(get_current_user)):
    """Spustí hunter.py na pozadí (stáhne nové články)."""
    try:
        subprocess.Popen(
            f"cd {RSSHUNTER_DIR} && nohup {PYTHON_BIN} hunter.py > hunter.log 2>&1 &",
            shell=True,
            preexec_fn=os.setpgrp
        )
        return {"message": "Spuštěn hunter.py (stahování nových článků)"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba: {str(e)}")

@router.post("/api/control/start-translation")
async def start_translation(request: Request, current_user=Depends(get_current_user)):
    """
    Spustí překlad na PC (fh_client.py) přes SSH.
    """
    try:
        # Příkaz se spustí na PC (odkomentuj a uprav podle sebe)
        # POZOR: Toto spustí run_fh_loop.sh (nekonečná smyčka). 
        # Pokud ho už máš spuštěný, spustí se další instance!
        command = "ssh vana@192.168.1.56 'nohup /home/vana/run_fh_loop.sh > /home/vana/fh_loop.log 2>&1 &'"
        
        subprocess.Popen(command, shell=True, preexec_fn=os.setpgrp)
        
        return {"message": "Překlad na PC byl spuštěn (přes SSH)."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chyba: {str(e)}")
    
def get_router():
    return router