from datetime import date
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver

from research.brief import markdown_download_html, render_brief
from research.graph import build_graph
from research.grounding import ground_profile
from research.models import CompetitorPick, DiscoverResult, ExtractResult


HITS = [
    {
        "title": "Notion",
        "url": "https://www.notion.com",
        "content": "Notion is a connected workspace for notes and projects.",
    },
    {
        "title": "Alternatives",
        "url": "https://example.com/notion-alternatives",
        "content": "Coda, Confluence, and Slite are often compared with Notion.",
    },
    {
        "title": "Coda pricing",
        "url": "https://coda.io/pricing",
        "content": "Coda Pro is $12 per maker per month.",
    },
]


class ScriptedDeps:
    def __init__(self, search):
        self.search = search
        self.tasks = []

    def complete(self, task, payload, schema):
        self.tasks.append(task)
        if schema is DiscoverResult:
            return DiscoverResult(
                resolved=True,
                summary="Notion is a connected workspace for notes and projects.",
                summary_source_urls=["https://www.notion.com"],
                competitors=[
                    CompetitorPick(
                        name="Coda",
                        website="https://coda.io",
                        reason="Docs that add tables and automations.",
                        source_urls=["https://example.com/notion-alternatives"],
                    ),
                    CompetitorPick(
                        name="Confluence",
                        website="https://www.atlassian.com/software/confluence",
                        reason="A wiki used by teams that also evaluate Notion.",
                        source_urls=["https://example.com/notion-alternatives"],
                    ),
                    CompetitorPick(
                        name="Slite",
                        website="https://slite.com",
                        reason="A team knowledge base compared with Notion.",
                        source_urls=["https://example.com/notion-alternatives"],
                    ),
                    CompetitorPick(
                        name="Invented",
                        website="https://invented.example",
                        reason="This source was not in the search results.",
                        source_urls=["https://not-in-the-results.example"],
                    ),
                ],
            )
        return ExtractResult(
            pricing="Coda Pro is $12 per maker per month.",
            features=["Docs", "Automations"],
            positioning="A doc that works like a toolkit for teams.",
            recent_news=["Coda announced a new AI assistant."],
            source_urls=["https://coda.io/pricing"],
        )


def initial(company="Notion"):
    return {
        "company": company,
        "company_summary": "",
        "summary_sources": [],
        "competitors": [],
        "packets": [],
        "gathered": [],
        "profiles": [],
        "brief_markdown": "",
        "status": "running",
        "user_message": "",
        "approved": False,
        "saved_path": "",
        "log": [],
    }


def test_unsourced_profile_is_wiped():
    extracted = ExtractResult(
        pricing="$1",
        features=["Secret feature"],
        positioning="Made up",
        recent_news=["Not in the pages"],
        source_urls=["https://not-in-the-results.example"],
    )
    profile = ground_profile({"name": "Coda", "website": "", "reason": "Because"}, extracted, HITS)
    assert profile["pricing"] == "not found"
    assert profile["features"] == []
    assert profile["sources"] == []
    assert profile["note"]


def test_pipeline_waits_for_approval_and_keeps_a_failed_competitor(tmp_path):
    def search(query):
        if "Slite" in query:
            return {"query": query, "hits": [], "error": None, "attempts": 1}
        return {"query": query, "hits": HITS, "error": None, "attempts": 1}

    deps = ScriptedDeps(search)
    app = build_graph(deps, MemorySaver(), tmp_path)
    config = {"configurable": {"thread_id": "brief-1"}}
    updates = list(app.stream(initial(), config, stream_mode="updates"))
    assert any("compile" in update for update in updates)
    assert all("save" not in update for update in updates)

    snapshot = app.get_state(config)
    assert snapshot.next == ("save",)
    values = snapshot.values
    assert values["status"] == "awaiting_approval"
    names = [profile["name"] for profile in values["profiles"]]
    assert names == ["Coda", "Confluence", "Slite"]
    slite = values["profiles"][2]
    assert slite["pricing"] == "not found"
    assert "not found" in values["brief_markdown"]
    assert "Invented" not in values["brief_markdown"]
    assert list(tmp_path.glob("*.md")) == []
    assert deps.tasks.count("extract") == 2

    app.update_state(config, {"approved": True})
    app.invoke(None, config)
    saved = app.get_state(config)
    assert saved.next == ()
    assert saved.values["status"] == "saved"
    written = Path(saved.values["saved_path"])
    assert written.exists()
    assert written.parent == tmp_path
    assert "Coda Pro is $12 per maker per month." in written.read_text(encoding="utf-8")


def test_resume_without_approval_does_not_write(tmp_path):
    deps = ScriptedDeps(
        lambda query: {"query": query, "hits": HITS, "error": None, "attempts": 1}
    )
    app = build_graph(deps, MemorySaver(), tmp_path)
    config = {"configurable": {"thread_id": "draft"}}
    app.invoke(initial(), config)
    assert app.get_state(config).next == ("save",)
    app.invoke(None, config)
    saved = app.get_state(config)
    assert saved.values["status"] == "awaiting_approval"
    assert list(tmp_path.glob("*.md")) == []


def test_ambiguous_company_stops_before_gather(tmp_path):
    class Ambiguous(ScriptedDeps):
        def complete(self, task, payload, schema):
            self.tasks.append(task)
            return DiscoverResult(resolved=False, message="Did you mean Notion Labs or another Notion?")

    deps = Ambiguous(lambda query: {"query": query, "hits": HITS, "error": None, "attempts": 1})
    app = build_graph(deps, MemorySaver(), tmp_path)
    config = {"configurable": {"thread_id": "ambiguous"}}
    app.invoke(initial("Notion"), config)
    snapshot = app.get_state(config)
    assert snapshot.next == ()
    assert snapshot.values["status"] == "needs_input"
    assert "Did you mean" in snapshot.values["user_message"]
    assert snapshot.values["profiles"] == []


def test_search_outage_stops_without_inventing_competitors(tmp_path):
    deps = ScriptedDeps(
        lambda query: {"query": query, "hits": [], "error": "timed out", "attempts": 2}
    )
    app = build_graph(deps, MemorySaver(), tmp_path)
    config = {"configurable": {"thread_id": "outage"}}
    app.invoke(initial(), config)
    snapshot = app.get_state(config)
    assert snapshot.values["status"] == "failed"
    assert snapshot.values["competitors"] == []
    assert deps.tasks == []


def test_brief_renders_gaps_without_adding_facts():
    text = render_brief(
        {
            "company": "Notion",
            "company_summary": "",
            "summary_sources": [],
            "profiles": [
                {
                    "name": "Coda",
                    "website": "https://coda.io",
                    "reason": "Compared in the search results.",
                    "pricing": "not found",
                    "features": [],
                    "positioning": "not found",
                    "recent_news": [],
                    "sources": ["https://coda.io/pricing"],
                    "note": "",
                }
            ],
        },
        today=date(2026, 11, 29),
    )
    download = markdown_download_html("notion.md", text)
    assert "/media/" not in download
    assert "notion.md" in download
    assert "Blob" in download
    assert "Prepared 2026-11-29" in text
    assert "Coda" in text
    assert "pricing not found" in text
    assert "$" not in text
