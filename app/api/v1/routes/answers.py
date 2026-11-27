from fastapi import APIRouter

from app.schemas.answer import AnswerRequest, AnswerResponse
from app.services.generation import answer_question

router = APIRouter()


@router.post("", response_model=AnswerResponse)
async def answer(request: AnswerRequest) -> AnswerResponse:
    return await answer_question(request)
