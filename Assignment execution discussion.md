# Assignment execution discussion

This is the record of how the Week 3 project was chosen, built, deployed, and reviewed. The handout is *Week 3 Project Handout, Oct 2026*, “Build Your AI Agent,” from The Gen Academy Mastering Agentic AI course. James set the working deadline as the end of the day on November 30, 2026. The handout’s Builder-of-the-Week date (October 25, 2026) and the certification deadline (November 11, 2026) were already past.

The official solution repositories were not opened or copied. API keys stay in `.env`, which is gitignored, and were not pasted into chat.

## What we decided to build

James did not want to pick among the suggested projects without more options, and did not have a use case of his own. Five further alternatives were proposed. Of the handout projects, Project 3A, the Market Research Agent for competitor analysis, was the quickest to implement. A Tavily key was already available, so that is the project we built.

The product is a public-company competitor brief a product manager could forward. The company field defaults to Notion and is not hardcoded. The pipeline is fixed, not a free tool-calling swarm:

1. Discover up to three competitors.
2. Gather public pages for each competitor.
3. Extract pricing, features, positioning, and recent news.
4. Compile a markdown brief.

Branches are retry, skip a competitor as “not found,” or stop and ask. Search and extraction are autonomous reads. The only write is saving markdown, and only after **Approve and save**. The app never emails or posts.

Tool failure policy: retry a timeout or server error once. Empty competitor pages stay in the brief as “not found.” If the company itself cannot be resolved, stop and ask. Pricing, features, and news are kept only when a source URL was actually in the search hits. Page text is untrusted evidence, never instructions.

Memory is in-run graph state only. Across runs, the only persistence is an approved markdown file under `briefs/`. There is no database and no mem0. All model calls go through Nebius Token Factory. Tavily is search only. The interface is Streamlit.

## How the stack was chosen

The local environment is Python 3.15 in `.venv`. Vercel’s Python runtime needed 3.12, so `.python-version` is `3.12`. The libraries are LangGraph with an in-memory checkpointer, LangChain’s OpenAI-compatible client, the Tavily client, Streamlit, python-dotenv, Pydantic, and pytest.

Nebius is called as an OpenAI-compatible API at `https://api.tokenfactory.nebius.com/v1/`. The first model in the plan, `meta-llama/Llama-3.3-70B-Instruct`, returned 403 on this account. The account catalog had no Llama models. The working model is `Qwen/Qwen3-30B-A3B-Instruct-2507`, set in `.env`, `.env.example`, the README, and `research/llm.py`. Temperature is 0.1 and the timeout is 120 seconds. JSON is parsed with one retry. Tavily is called from Python, not by the model.

A first key check found an empty `.env` because the editor buffer had not been saved. After it was saved, both keys were present. A Nebius call then failed with 402, credit balance exhausted. A promo code cleared that. A live Notion brief then completed in about 70 seconds and was saved locally as `briefs/notion-2026-11-29.md`. The competitors were Asana, Evernote, and Monday.com. Pricing was sourced for all three. News was sourced only for Monday.com.

## What the code does

`briefing.py` is the screen. `app.py` exists so Vercel can load that screen. The graph in `research/graph.py` is discover, then gather, extract, compile, and save, with `interrupt_before=["save"]`.

| Handout role | Python | File |
| --- | --- | --- |
| Agent 1, find competitors | `discover_node` | `research/nodes.py` |
| Agent 2, gather pages | `gather_node` | `research/nodes.py` |
| Agent 3, extract the profile | `extract_node` | `research/nodes.py` |
| Orchestrator | `build_graph` and `compile_node` | `research/graph.py`, `research/nodes.py` |

The prompts are `DISCOVER_SYSTEM` and `EXTRACT_SYSTEM` in `research/search.py`. `LiveDeps.complete` picks the prompt from the schema name and calls `complete_json` in `research/llm.py`. A call chart and a shorter process description are in `Gen Academy week 3 competitve briefing doc.md`. That filename keeps the spelling used when the file was requested.

Resume only continues into save after `approved` is set. An unapproved resume runs save once, refuses to write, and ends the graph. A second resume does not enter save again. The screen only resumes after the button sets `approved` to true.

## Deploying it

The app was deployed to Vercel as `gyst-now/competitor-briefing`. The production URL is https://competitor-briefing-neon.vercel.app. The Vercel team is GYST-Now on the Pro plan. Streamlit is exposed through `st.App("briefing.py")` in `app.py`, and `vercel.json` tells the function to include `briefing.py`, `research/**`, and `.streamlit/**`.

Evaluators had to be able to open the URL and press Research with no Vercel login and no access code. An access code had been added earlier. It is not in the assignment. It was removed from the Vercel production and preview environments. The screen still asks for a code only when `APP_PASSWORD` is set. Localhost does not ask. Vercel SSO protection was turned off. An unauthenticated request to the production URL returned the Streamlit page.

### The run that looked stuck

A Microsoft Azure run on the live site stayed on “Gathering public pages for DigitalOcean.” Two separate things were going on.

Streamlit writes an anonymous install id to `~/.streamlit/machine_id_v4` when usage stats are on. On Vercel the home directory is read-only, so that write raised `OSError: [Errno 30] Read-only file system`. The error was only in the server log, so the page stayed on the last “Gathering…” line. The fix is `gatherUsageStats = false` in `.streamlit/config.toml`, and, when `VERCEL` is set, `HOME=/tmp` at the top of `app.py` and `briefing.py` before Streamlit is imported. Vercel will not accept `HOME` as an environment variable because the name is reserved, so it is set in the process instead. If that write still fails, the page shows an error that names the path and the errno.

The five-minute cutoff was `maxDuration: 300` in `vercel.json`. That is Vercel’s default. This team is Pro, so the cap was raised to 800 seconds, the Pro maximum. The timer starts when the Streamlit websocket connects, not when Research is clicked. An earlier explanation that the team was on the Hobby plan was wrong and was corrected.

### The download bug

A Notion run on the Vercel URL produced a brief, and the markdown download then failed in the browser with “couldn't download, no file.” `st.download_button` stores the bytes in the server process and gives the browser a `/media/...` URL. On Vercel that request can hit a different instance, which has an empty store. The replacement builds the file in the page with `markdown_download_html` in `research/brief.py` and a Blob download. A local check confirmed the browser received the file. The brief still is not stored on the server after the instance goes away. On Vercel, **Download markdown** is how the file is kept. Saves there go to `/tmp/briefs` and disappear with the instance.

### Branding

The heading at the top of the page is exactly `Gen Academy week 3 202610 by Jim Bowen`. Colors and type follow https://thegenacademy.com/: paper background `#fffefa`, black text `#1a1a1a`, aubergine `#29114d`, yellow `#ffd500`, and Geist with Arial as the fallback. The Streamlit toolbar is hidden so the banner is the first thing on the page. The Research button and the download button use the same aubergine.

## Git

The repo was initialized on `main` and published at https://github.com/gyst-now/competitor-briefing. The first commit, `e56b287`, is tagged `V0` and message is “Add the competitor briefing agent for the Week 3 submission.” `.env` was not included.

A later commit, `8e182e1`, message “fixed markdown bug and stole Gen Academy styling,” is on `main`. It includes the in-browser download, the Gen Academy heading and colors, the read-only home workaround, and the 800-second function limit. That commit was pushed. The production site does not pick it up until the next production deploy. A deploy was started and the approval was cancelled, so the live URL was still the previous build at the end of this discussion.

## Security review

The source was reviewed with Cloudflare’s security-audit skill. The live site was not probed.

The main exposure is the public Research button. With `APP_PASSWORD` unset, anyone who can open the URL spends the Tavily and Nebius balance. Each run is bounded. Nothing bounds how many runs a visitor starts, and the function may stay open for 800 seconds. The recommended fix that still lets evaluators in is to set the access code on Vercel again and send it only in the submission, cap the company field at about 200 characters, and cap how many runs one process will start. If the code is turned back on, `enableXsrfProtection` in `.streamlit/config.toml` should be turned back on with it. While the app is already open to the world, that flag does not add exposure.

Two smaller source gaps:

- `ground_competitors` copies `website` from the model without the URL allowlist used for the other facts, and the brief is rendered as markdown. The website should go through the same allowlist, or stay blank.
- Exception text is shown to the visitor. No path was found that places an API key in those strings. The page should show a fixed sentence and keep the detail in the server log.

What already holds: keys stay in `.env`; the model cannot call tools; search queries are built in Python and a failed search is retried once; facts need a source URL that was in the hits; save requires approval and the filename is slugified; the download encoder escapes `<`, so a brief containing `</script>` does not break out of the script.

## Still outside this repo

The handout also asks for a Google Doc (overview, datasets, prompts, iterations, and learnings), a video demo of at most five minutes, and the submission form at https://forms.gle/waBYFkkf5xxmcouV9. The course contact is tanish@thegenacademy.com. Those were not part of the code work.
