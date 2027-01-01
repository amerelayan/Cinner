import logging

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, field_validator

from app.auth import get_optional_user

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_MESSAGE_LENGTH = 2000
MAX_EMAIL_LENGTH = 254
# The form is open to logged-out visitors, so a total daily cap keeps a spam script
# from filling the free database. Far above what real visitors would send.
MAX_MESSAGES_PER_DAY = 200


class FeedbackCreate(BaseModel):
    message: str
    email: str | None = None
    # Honeypot: hidden in the form, so only bots fill it in.
    website: str = ""

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        # Postgres text can't store NUL characters.
        value = value.replace("\x00", "").strip()
        if not value:
            raise ValueError("message must not be empty")
        if len(value) > MAX_MESSAGE_LENGTH:
            raise ValueError(f"message must be at most {MAX_MESSAGE_LENGTH} characters")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        value = (value or "").replace("\x00", "").strip()
        if not value:
            return None
        if "@" not in value or len(value) > MAX_EMAIL_LENGTH:
            raise ValueError("email is not valid")
        return value


@router.post("/feedback", status_code=201)
async def create_feedback(
    payload: FeedbackCreate, request: Request, user: dict | None = Depends(get_optional_user)
):
    if payload.website:
        # Look successful, so the bot has no reason to try another way.
        return {"status": "received"}

    try:
        async with request.app.state.pool.acquire() as conn:
            sent_today = await conn.fetchval(
                "SELECT count(*) FROM public.feedback WHERE created_at > now() - interval '1 day'"
            )
            if sent_today >= MAX_MESSAGES_PER_DAY:
                raise HTTPException(
                    status_code=429, detail="Too much feedback today. Please try again tomorrow."
                )
            await conn.execute(
                "INSERT INTO public.feedback (user_id, message, email) VALUES ($1, $2, $3)",
                user["sub"] if user else None,
                payload.message,
                payload.email,
            )
    except asyncpg.UndefinedTableError:
        logger.error("public.feedback does not exist: run backend/sql/feedback.sql")
        raise HTTPException(status_code=503, detail="Feedback isn't available right now.")
    return {"status": "received"}
