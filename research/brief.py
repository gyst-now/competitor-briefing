import json
import re
from datetime import date


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "company"


def _cell(text: str) -> str:
    return " ".join(text.replace("|", "/").split())


def _bullets(items: list[str]) -> str:
    if not items:
        return "not found"
    return "\n".join(f"- {item}" for item in items)


def render_brief(state: dict, *, today: date | None = None) -> str:
    today = today or date.today()
    company = state["company"].strip()
    lines = [
        f"# Competitor briefing: {company}",
        "",
        f"Prepared {today.isoformat()} from public web search. "
        "A statement appears here only when a retrieved page supported it. "
        '"not found" means this run did not return a usable source for that point.',
        "",
    ]
    summary = (state.get("company_summary") or "").strip()
    if summary:
        lines.extend([summary, ""])
        sources = state.get("summary_sources") or []
        if sources:
            lines.extend(["Sources for the company summary:", ""])
            lines.extend(f"- {url}" for url in sources)
            lines.append("")

    profiles = state.get("profiles") or []
    lines.extend(["## Comparison", "", "| Competitor | Why it is here | Pricing | Positioning |", "| --- | --- | --- | --- |"])
    for profile in profiles:
        lines.append(
            "| {name} | {reason} | {pricing} | {positioning} |".format(
                name=_cell(profile["name"]),
                reason=_cell(profile.get("reason") or "not found"),
                pricing=_cell(profile.get("pricing") or "not found"),
                positioning=_cell(profile.get("positioning") or "not found"),
            )
        )
    lines.append("")

    gaps = []
    for profile in profiles:
        lines.extend([f"## {profile['name']}", ""])
        website = (profile.get("website") or "").strip()
        if website:
            lines.extend([f"Website: {website}", ""])
        lines.extend(
            [
                "### Pricing",
                "",
                profile.get("pricing") or "not found",
                "",
                "### Core features",
                "",
                _bullets(profile.get("features") or []),
                "",
                "### Positioning",
                "",
                profile.get("positioning") or "not found",
                "",
                "### Recent news",
                "",
                _bullets(profile.get("recent_news") or []),
                "",
                "### Sources",
                "",
            ]
        )
        sources = profile.get("sources") or []
        if sources:
            lines.extend(f"- {url}" for url in sources)
        else:
            lines.append("- not found")
        note = (profile.get("note") or "").strip()
        if note:
            lines.extend(["", note])
        if note:
            gaps.append(f"{profile['name']}: {note}")
        elif not sources:
            gaps.append(f"{profile['name']}: no sourced pages in this run.")
        else:
            for label, value in (
                ("pricing", profile.get("pricing")),
                ("positioning", profile.get("positioning")),
            ):
                if (value or "not found") == "not found":
                    gaps.append(f"{profile['name']}: {label} not found.")
            if not profile.get("features"):
                gaps.append(f"{profile['name']}: features not found.")
            if not profile.get("recent_news"):
                gaps.append(f"{profile['name']}: recent news not found.")
        lines.append("")

    lines.extend(["## Gaps", ""])
    if gaps:
        seen = set()
        for gap in gaps:
            if gap in seen:
                continue
            seen.add(gap)
            lines.append(f"- {gap}")
    else:
        lines.append("- None recorded in this run.")
    lines.append("")
    return "\n".join(lines)


def markdown_download_html(filename: str, text: str) -> str:
    """A download control that keeps the file in the page.

    Streamlit's download button stores the bytes in the server process and
    hands the browser a /media URL. On Vercel that fetch can hit a different
    instance, which has no file, and the browser reports that the download
    failed. This button builds the file in the browser from the brief text.
    """
    payload = json.dumps(text).replace("<", "\\u003c")
    name = json.dumps(filename).replace("<", "\\u003c")
    return f"""
<button type="button" id="brief-download"
  style="background:#29114d;color:#fafaf1;border:0;border-radius:8px;padding:0.5rem 0.9rem;font:inherit;cursor:pointer;">
  Download markdown
</button>
<script>
document.getElementById("brief-download").addEventListener("click", () => {{
  const blob = new Blob([{payload}], {{type: "text/markdown;charset=utf-8"}});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = {name};
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}});
</script>
"""
