import operator
from typing import Annotated, TypedDict


class ResearchState(TypedDict):
    company: str
    company_summary: str
    summary_sources: list[str]
    competitors: list[dict]
    packets: list[dict]
    gathered: list[dict]
    profiles: list[dict]
    brief_markdown: str
    status: str
    user_message: str
    approved: bool
    saved_path: str
    log: Annotated[list[str], operator.add]
