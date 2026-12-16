from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.router import api_router
from app.core.config import settings
from app.db.init_db import init_db
from app.simulation.service import simulation_service

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    await simulation_service.restore()
    try:
        yield
    finally:
        await simulation_service.pause_all()

app = FastAPI(title=settings.app_name, version="0.3.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router, prefix=settings.api_v1_prefix)

@app.get("/")
def root() -> dict[str, str]:
    return {"name": settings.app_name, "phase": "machine-monitoring", "status": "running"}
