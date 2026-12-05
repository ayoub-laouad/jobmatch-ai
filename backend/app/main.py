import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.migrations import upgrade_database
from app.modules.ai import llm
from app.modules.applications.router import router as applications_router
from app.modules.auth.router import router as auth_router
from app.modules.cv.router import router as cv_router
from app.modules.interviews.router import router as interviews_router
from app.modules.jobs.router import router as jobs_router
from app.modules.matching import embeddings
from app.modules.profile.router import router as profile_router

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    upgrade_database()  # applique les migrations Alembic au démarrage
    threading.Thread(target=embeddings.warm_up, daemon=True).start()
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan,
              description="API de la plateforme de recherche d'emploi intelligente")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_origin_regex=r"chrome-extension://[a-p]{32}",  # extension de pré-remplissage
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["Content-Disposition"])

API = "/api"
app.include_router(auth_router, prefix=API)
app.include_router(profile_router, prefix=API)
app.include_router(cv_router, prefix=API)
app.include_router(jobs_router, prefix=API)
app.include_router(applications_router, prefix=API)
app.include_router(interviews_router, prefix=API)


@app.get(f"{API}/health", tags=["system"])
def health():
    return {"status": "ok", "llm": llm.status(), "embeddings": embeddings.status()}
