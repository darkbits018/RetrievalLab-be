from fastapi import APIRouter, Request

from app.schemas.answer import AnswerRequest, AnswerResponse
from app.services.generation import answer_question

router = APIRouter()


@router.post("", response_model=AnswerResponse)
async def answer(payload: AnswerRequest, request: Request) -> AnswerResponse:
    return await answer_question(payload, workspace_id=request.state.workspace_id)
