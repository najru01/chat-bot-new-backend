from fastapi import APIRouter

router = APIRouter()

@router.get("/")
async def root():
    return {"message": "This Backend is running"}