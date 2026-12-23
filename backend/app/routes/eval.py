from fastapi import APIRouter

from ..database import create, session
from ..models import Profile

router = APIRouter()


@router.post("/eval/token")
async def token(body: Profile):
    return session(create(body.model_dump(exclude_none=True)))
