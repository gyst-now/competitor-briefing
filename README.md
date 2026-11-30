# Competitor briefing

A market-research agent for the Week 3 project. You name a company. The agent searches the public web, names up to three competitors, and drafts a briefing with pricing, features, positioning, and recent news. It saves the markdown file only after you approve it.

## Setup

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Put your keys in `.env`:

```
TAVILY_API_KEY=tvly-...
NEBIUS_API_KEY=...
NEBIUS_MODEL=Qwen/Qwen3-30B-A3B-Instruct-2507
```

## Run

```powershell
.venv\Scripts\python -m streamlit run briefing.py
```
OR FOR BROWSER: 
```
https://competitor-briefing-neon.vercel.app/
```

The company field starts as Notion. Change it to research someone else. Approve the brief to write it under `briefs/`. `app.py` is the Vercel entrypoint.

## Checks

```powershell
.venv\Scripts\python -m pytest
```
