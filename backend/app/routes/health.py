from fastapi import APIRouter

router = APIRouter()


@router.get("/health", tags=["System"])
def health():
    """API liveness only. Model readiness will be tracked separately."""
    return {"service": "carespace", "status": "ok"}
