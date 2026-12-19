import asyncio
import os
from contextlib import asynccontextmanager, suppress

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.health import router as health_router
from app.routes.videos import router as videos_router
from app.services.video_upload.storage import sweep


async def expire_results():
    while True:
        await asyncio.sleep(300)
        await asyncio.to_thread(sweep)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(sweep, recover=True)
    cleanup = asyncio.create_task(expire_results())
    try:
        yield
    finally:
        cleanup.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup


load_dotenv()
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
app = FastAPI(title="CareSpace API", version="0.3.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins.split(",") if origin.strip()],
    allow_methods=["GET", "POST", "DELETE"],
)
app.include_router(health_router)
app.include_router(videos_router)
