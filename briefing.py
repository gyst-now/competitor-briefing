import os

if os.getenv("VERCEL"):
    os.environ["HOME"] = "/tmp"

import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from langgraph.checkpoint.memory import MemorySaver

from research.brief import markdown_download_html
from research.graph import build_graph
from research.search import LiveDeps

load_dotenv()

def streamlit_home_error() -> str | None:
    """Streamlit writes an anonymous install id to ~/.streamlit on each new session."""
    home = Path.home()
    folder = home / ".streamlit"
    target = folder / "machine_id_v4"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
    except OSError as exc:
        reason = exc.strerror or exc.__class__.__name__
        code = f"errno {exc.errno}: " if exc.errno else ""
        return (
            f"Streamlit tried to save an anonymous install id at {target}. "
            f"The host refused the write ({code}{reason}). "
            "On Vercel only /tmp can be written. "
            "That error is raised inside Streamlit, outside this research run, "
            "so the page can stay on Researching with no message."
        )
    return None


st.set_page_config(page_title="Competitor briefing", layout="wide")
home_error = streamlit_home_error()
if home_error:
    st.error(home_error)
st.markdown(
    """
    <style>
    @import url("https://cdn.jsdelivr.net/fontsource/css/geist-sans@5.2.5/index.min.css");
    html, body, [class*="css"] {font-family: "Geist", Arial, sans-serif;}
    .stApp {background: #fffefa; color: #1a1a1a;}
    [data-testid="stHeader"], [data-testid="stToolbar"], footer {display: none;}
    .block-container {max-width: 860px; padding-top: 0;}
    .stApp > .stAppHeader, header[data-testid="stHeader"] {display: none;}
    h1, h2, h3 {letter-spacing: -0.02em; color: #1a1a1a;}
    header.tga-top {
      margin: 0 0 1.35rem 0;
      background: #29114d;
      color: #fafaf1;
      border-radius: 0 0 12px 12px;
      overflow: hidden;
    }
    header.tga-top .tga-stripe {height: 6px; background: #ffd500;}
    header.tga-top h1 {
      margin: 0;
      padding: 0.95rem 1.15rem 1.05rem;
      color: #fafaf1 !important;
      font-family: "Geist", Arial, sans-serif;
      font-size: 1.35rem;
      font-weight: 600;
      letter-spacing: -0.02em;
      line-height: 1.25;
    }
    </style>
    <header class="tga-top">
      <div class="tga-stripe"></div>
      <h1>Gen Academy week 3 202610 by Jim Bowen</h1>
    </header>
    """,
    unsafe_allow_html=True,
)

gate = os.getenv("APP_PASSWORD", "").strip()
if gate:
    if not st.session_state.get("unlocked"):
        st.title("Competitor briefing")
        entered = st.text_input("Access code", type="password")
        if st.button("Continue"):
            if entered.strip() == gate:
                st.session_state.unlocked = True
                st.rerun()
            else:
                st.error("That code does not match.")
        st.stop()


def briefs_directory() -> Path:
    if os.getenv("VERCEL"):
        return Path("/tmp/briefs")
    return Path("briefs")


@st.cache_resource
def get_graph():
    return build_graph(LiveDeps(), MemorySaver(), briefs_directory())


def missing_keys() -> list[str]:
    load_dotenv()
    return [name for name in ("TAVILY_API_KEY", "NEBIUS_API_KEY") if not os.getenv(name)]


def blank_state(company: str) -> dict:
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


st.title("Competitor briefing")
st.caption(
    "Finds three competitors, reads public pages for pricing, features, positioning, and news, "
    "and waits for your approval before it saves a brief."
)

company = st.text_input("Company", value="Notion")
missing = missing_keys()
if missing:
    if os.getenv("VERCEL"):
        st.warning("This deployment is missing " + " and ".join(missing) + ".")
    else:
        st.warning(
            "Add " + " and ".join(missing) + " to the .env file in this folder, save it, then reload."
        )
        st.button("Reload after saving .env")

run = st.button(
    "Research",
    type="primary",
    disabled=bool(missing) or not company.strip(),
)

if "thread_id" not in st.session_state:
    st.session_state.thread_id = None

graph = get_graph()


def thread_config() -> dict:
    return {"configurable": {"thread_id": st.session_state.thread_id}}


if run:
    st.session_state.thread_id = str(uuid.uuid4())
    with st.status("Researching...", expanded=True) as status_box:
        try:
            for update in graph.stream(
                blank_state(company.strip()),
                thread_config(),
                stream_mode="updates",
            ):
                for payload in update.values():
                    for line in payload.get("log") or []:
                        status_box.write(line)
            outcome = (graph.get_state(thread_config()).values or {}).get("status")
            if outcome == "failed":
                status_box.update(label="Research stopped", state="error")
            elif outcome == "needs_input":
                status_box.update(label="Need a clearer company name", state="complete")
            else:
                status_box.update(label="Research paused for review", state="complete")
        except Exception as exc:
            status_box.update(label="Research stopped", state="error")
            status_box.write(f"{exc.__class__.__name__}: {exc}")
            st.error(f"The run stopped: {exc.__class__.__name__}: {exc}")

if not st.session_state.thread_id:
    st.stop()

snapshot = graph.get_state(thread_config())
values = snapshot.values or {}
status = values.get("status", "")
message = (values.get("user_message") or "").strip()

if status == "needs_input" and message:
    st.warning(message)
elif status == "failed" and message:
    st.error(message)
elif message and status == "saved":
    st.success(message)

brief = values.get("brief_markdown") or ""
if brief:
    st.markdown(brief)

if status == "saved" and brief:
    saved_name = Path(values.get("saved_path") or "brief.md").name
    st.html(markdown_download_html(saved_name, brief), unsafe_allow_javascript=True)

waiting_to_save = bool(snapshot.next) and "save" in snapshot.next
if waiting_to_save:
    st.info("Nothing has been written yet. Approve the brief to save it as markdown.")
    if st.button("Approve and save"):
        graph.update_state(thread_config(), {"approved": True})
        graph.invoke(None, thread_config())
        st.rerun()

log = values.get("log") or []
if log:
    with st.expander("Run log"):
        for line in log:
            st.write(line)
