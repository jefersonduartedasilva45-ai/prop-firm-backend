"""
AI response parsing utilities.

Extracts the repeated pattern of:
  1. Calling the Anthropic API
  2. Stripping markdown code fences
  3. Parsing JSON into a Pydantic model
"""

import json
import re
from typing import TypeVar

from fastapi import HTTPException
from pydantic import BaseModel

from app.config import AI_CLIENT

T = TypeVar("T", bound=BaseModel)


def strip_code_fences(text: str) -> str:
    """Remove markdown ```json ... ``` wrappers from AI output."""
    return re.sub(r"^```json\s*|\s*```$", "", text.strip(), flags=re.MULTILINE)


def parse_ai_json_response(raw_text: str, model_class: type[T]) -> T:
    """Parse raw AI text into a validated Pydantic model.

    Handles:
      - Leading/trailing whitespace
      - Markdown code fence wrappers
      - JSON decode errors → HTTPException 422
      - Pydantic validation errors → HTTPException 422
    """
    cleaned = strip_code_fences(raw_text)
    try:
        return model_class(**json.loads(cleaned))
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(status_code=422, detail=f"IA retornou JSON inválido: {e}")


def call_ai_classifier(system_prompt: str, user_message: str) -> str:
    """Call the Anthropic API and return the raw response text.

    Centralizes model selection and token config so changes
    propagate everywhere.
    """
    response = AI_CLIENT.messages.create(
        model="claude-opus-4-5",
        max_tokens=1500,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    return response.content[0].text
