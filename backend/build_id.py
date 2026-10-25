from fastapi import APIRouter

BUILD_ID = "v2026.10.25-2052"

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/version", summary="Build id of the running code")
async def version():
    return {"build_id": BUILD_ID}
