from urllib.parse import urlsplit, urlunsplit

NOT_FOUND = "not found"


def norm_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    if not parts.netloc:
        return raw.rstrip("/").lower()
    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    scheme = (parts.scheme or "https").lower()
    path = parts.path.rstrip("/")
    return urlunsplit((scheme, netloc, path, "", ""))


def dedupe_hits(hits: list[dict]) -> list[dict]:
    seen = set()
    kept = []
    for hit in hits:
        key = norm_url(hit.get("url", ""))
        if not key or key in seen:
            continue
        seen.add(key)
        kept.append(hit)
    return kept


def allowed_urls(urls: list[str], hits: list[dict]) -> list[str]:
    known = {norm_url(hit.get("url", "")) for hit in hits}
    kept = []
    seen = set()
    for url in urls:
        key = norm_url(url)
        if not key or key not in known or key in seen:
            continue
        seen.add(key)
        kept.append(url.strip())
    return kept


def ground_competitors(picks: list, hits: list[dict]) -> list[dict]:
    grounded = []
    for pick in picks:
        name = pick.name.strip()
        sources = allowed_urls(pick.source_urls, hits)
        if not name or not sources:
            continue
        grounded.append(
            {
                "name": name,
                "website": pick.website.strip(),
                "reason": pick.reason.strip(),
                "sources": sources,
            }
        )
        if len(grounded) == 3:
            break
    return grounded


def ground_summary(summary: str, source_urls: list[str], hits: list[dict]) -> tuple[str, list[str]]:
    sources = allowed_urls(source_urls, hits)
    text = summary.strip()
    if not text or not sources:
        return "", []
    return text, sources


def empty_profile(competitor: dict, note: str) -> dict:
    return {
        "name": competitor["name"],
        "website": competitor.get("website", ""),
        "reason": competitor.get("reason", ""),
        "pricing": NOT_FOUND,
        "features": [],
        "positioning": NOT_FOUND,
        "recent_news": [],
        "sources": [],
        "note": note,
    }


def ground_profile(competitor: dict, extracted, hits: list[dict]) -> dict:
    sources = allowed_urls(extracted.source_urls, hits)
    if not sources:
        return empty_profile(
            competitor,
            "The model cited pages that were not in the search results, so the profile was dropped.",
        )
    features = [item.strip() for item in extracted.features if item and item.strip()]
    news = [item.strip() for item in extracted.recent_news if item and item.strip()]
    pricing = (extracted.pricing or "").strip() or NOT_FOUND
    positioning = (extracted.positioning or "").strip() or NOT_FOUND
    return {
        "name": competitor["name"],
        "website": competitor.get("website", ""),
        "reason": competitor.get("reason", ""),
        "pricing": pricing,
        "features": features,
        "positioning": positioning,
        "recent_news": news,
        "sources": sources,
        "note": "",
    }
