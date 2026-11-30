import json
import os
import re
from typing import TypeVar

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

NEBIUS_BASE_URL = "https://api.tokenfactory.nebius.com/v1/"
DEFAULT_MODEL = "Qwen/Qwen3-30B-A3B-Instruct-2507"


def message_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                parts.append(str(block.get("text") or ""))
        return "\n".join(parts)
    return str(content)


def extract_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("model reply did not contain a JSON object")
    return json.loads(cleaned[start : end + 1])


def complete_json(system: str, user: str, schema: type[T]) -> T:
    load_dotenv()
    api_key = os.getenv("NEBIUS_API_KEY")
    if not api_key:
        raise RuntimeError("NEBIUS_API_KEY is not set in .env")
    model = os.getenv("NEBIUS_MODEL", DEFAULT_MODEL)
    llm = ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url=NEBIUS_BASE_URL,
        temperature=0.1,
        timeout=120,
    )
    instruction = (
        f"{system}\n\n"
        "Return only a JSON object matching this schema. Do not wrap it in markdown.\n"
        f"{json.dumps(schema.model_json_schema())}"
    )
    prompt = user
    last_error: Exception | None = None
    for _attempt in (1, 2):
        response = llm.invoke(
            [SystemMessage(content=instruction), HumanMessage(content=prompt)]
        )
        try:
            return schema.model_validate(extract_json(message_text(response.content)))
        except (ValueError, json.JSONDecodeError, ValidationError) as exc:
            last_error = exc
            prompt = (
                f"{user}\n\nThe last reply was invalid JSON. "
                "Return only the JSON object, with no commentary."
            )
    raise RuntimeError(f"Model returned invalid JSON after a retry: {last_error}")
