from pydantic import BaseModel, Field


class CompetitorPick(BaseModel):
    name: str
    website: str = ""
    reason: str = ""
    source_urls: list[str] = Field(default_factory=list)


class DiscoverResult(BaseModel):
    resolved: bool
    message: str = ""
    summary: str = ""
    summary_source_urls: list[str] = Field(default_factory=list)
    competitors: list[CompetitorPick] = Field(default_factory=list)


class ExtractResult(BaseModel):
    pricing: str = "not found"
    features: list[str] = Field(default_factory=list)
    positioning: str = "not found"
    recent_news: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
