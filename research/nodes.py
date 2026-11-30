from research.brief import render_brief
from research.grounding import (
    dedupe_hits,
    empty_profile,
    ground_competitors,
    ground_profile,
    ground_summary,
)
from research.models import DiscoverResult, ExtractResult


def format_hits(hits: list[dict], limit: int = 12000) -> str:
    blocks = []
    used = 0
    for index, hit in enumerate(hits, start=1):
        block = (
            f"SOURCE {index}\n"
            f"TITLE: {hit.get('title', '')}\n"
            f"URL: {hit.get('url', '')}\n"
            f"TEXT:\n{hit.get('content', '')}\n"
        )
        if used + len(block) > limit:
            break
        blocks.append(block)
        used += len(block)
    return "\n".join(blocks) if blocks else "(no search results)"


def _record(result: dict, stage: str) -> dict:
    return {
        "stage": stage,
        "query": result["query"],
        "hits": result["hits"],
        "error": result["error"],
        "attempts": result["attempts"],
    }


def _search_notes(result: dict, label: str) -> list[str]:
    notes = []
    if result["error"]:
        notes.append(
            f"{label}: search failed for '{result['query']}' after {result['attempts']} attempt(s). Continuing."
        )
    elif result["attempts"] > 1:
        notes.append(f"{label}: retried '{result['query']}' once after a search error.")
    return notes


def discover_node(state: dict, deps) -> dict:
    company = state["company"].strip()
    log = [f"Searching for competitors of {company}."]
    queries = [
        f"{company} top competitors",
        f"{company} alternatives",
        f"{company} official website",
    ]
    results = []
    hits = []
    for query in queries:
        result = deps.search(query)
        results.append(result)
        hits.extend(result["hits"])
        log.extend(_search_notes(result, company))
    hits = dedupe_hits(hits)
    recorded = [_record(result, "discover") for result in results]
    if not hits and any(result["error"] for result in results):
        return {
            "status": "failed",
            "user_message": (
                "Search failed after a retry and returned no pages. "
                "Check the Tavily key and run again."
            ),
            "packets": recorded,
            "log": log,
        }
    if not hits:
        return {
            "status": "needs_input",
            "user_message": (
                f"Search returned no pages for {company}. Try the company's common name."
            ),
            "packets": recorded,
            "log": log + ["Stopped because search returned no pages."],
        }
    payload = f"Requested company: {company}\n\nSearch results:\n{format_hits(hits)}"
    try:
        parsed = deps.complete("discover", payload, DiscoverResult)
    except Exception as exc:
        return {
            "status": "failed",
            "user_message": f"The model could not read the search results after a retry. {exc}",
            "packets": recorded,
            "log": log + ["Competitor extraction failed."],
        }
    if not isinstance(parsed, DiscoverResult):
        parsed = DiscoverResult.model_validate(parsed)
    if not parsed.resolved:
        message = parsed.message.strip() or (
            f"I couldn't confirm {company} from the search results. Try the company's common name."
        )
        return {
            "status": "needs_input",
            "user_message": message,
            "packets": recorded,
            "log": log + ["Stopped before research because the company was ambiguous."],
        }
    competitors = ground_competitors(parsed.competitors, hits)
    summary, summary_sources = ground_summary(parsed.summary, parsed.summary_source_urls, hits)
    if not competitors:
        return {
            "status": "needs_input",
            "user_message": (
                f"Search ran, but it did not name competitors for {company} with a source I could keep. "
                "Try a more specific company name."
            ),
            "company_summary": summary,
            "summary_sources": summary_sources,
            "packets": recorded,
            "log": log + ["Stopped because no competitor had a source from the search results."],
        }
    names = ", ".join(item["name"] for item in competitors)
    return {
        "status": "running",
        "company_summary": summary,
        "summary_sources": summary_sources,
        "competitors": competitors,
        "packets": recorded,
        "log": log + [f"Found {len(competitors)} competitors: {names}."],
    }


def gather_node(state: dict, deps) -> dict:
    log = []
    packets = list(state.get("packets") or [])
    gathered = []
    for competitor in state["competitors"]:
        name = competitor["name"]
        log.append(f"Gathering public pages for {name}.")
        results = []
        for query in (
            f"{name} pricing",
            f"{name} product features",
            f"{name} latest news",
        ):
            result = deps.search(query)
            results.append(result)
            packets.append(_record(result, name))
            log.extend(_search_notes(result, name))
        hit_count = sum(len(result["hits"]) for result in results)
        if hit_count == 0:
            log.append(f"{name}: no usable pages. Those sections will say not found.")
        gathered.append({"name": name, "results": results})
    return {"packets": packets, "gathered": gathered, "log": log}


def extract_node(state: dict, deps) -> dict:
    log = []
    profiles = []
    by_name = {competitor["name"]: competitor for competitor in state["competitors"]}
    for packet in state.get("gathered") or []:
        competitor = by_name[packet["name"]]
        hits = dedupe_hits([hit for result in packet["results"] for hit in result["hits"]])
        if not hits:
            profiles.append(empty_profile(competitor, "No usable pages came back from search."))
            log.append(f"{competitor['name']}: skipped extraction because there were no pages.")
            continue
        payload = (
            f"Context company: {state['company']}\n"
            f"Competitor: {competitor['name']}\n\n"
            f"Search results:\n{format_hits(hits)}"
        )
        try:
            parsed = deps.complete("extract", payload, ExtractResult)
        except Exception:
            profiles.append(empty_profile(competitor, "Extraction failed after a retry."))
            log.append(f"{competitor['name']}: extraction failed. Sections say not found.")
            continue
        if not isinstance(parsed, ExtractResult):
            parsed = ExtractResult.model_validate(parsed)
        profile = ground_profile(competitor, parsed, hits)
        profiles.append(profile)
        if profile["note"]:
            log.append(f"{competitor['name']}: {profile['note']}")
        else:
            log.append(
                f"{competitor['name']}: extracted a profile from {len(profile['sources'])} sources."
            )
    return {"profiles": profiles, "log": log}


def compile_node(state: dict) -> dict:
    brief = render_brief(state)
    return {
        "brief_markdown": brief,
        "status": "awaiting_approval",
        "user_message": "Review the brief. It is saved only after you approve it.",
        "log": ["Brief drafted. Waiting for approval before saving."],
    }


def save_node(state: dict, briefs_dir) -> dict:
    from datetime import datetime

    from research.brief import slugify

    if not state.get("approved"):
        return {
            "status": "awaiting_approval",
            "user_message": "Approve the brief before it is saved.",
            "log": ["Save skipped. The brief is still a draft."],
        }
    briefs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d")
    path = briefs_dir / f"{slugify(state['company'])}-{stamp}.md"
    if path.exists():
        path = briefs_dir / f"{slugify(state['company'])}-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}.md"
    path.write_text(state.get("brief_markdown") or "", encoding="utf-8")
    return {
        "status": "saved",
        "saved_path": str(path),
        "user_message": f"Saved {path.name}",
        "log": [f"Saved the brief to {path}."],
    }
