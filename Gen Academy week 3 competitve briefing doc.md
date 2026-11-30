# Competitor briefing process

You type a company and press **Research**. `briefing.py` starts the graph in `research/graph.py`. The graph runs four steps on its own, stops for your approval, and writes the markdown only after **Approve and save**.

```mermaid
flowchart TD
  research["briefing.py: Research"] --> stream["graph.stream"]
  stream --> discover["discover_node"]
  discover --> searchD["LiveDeps.search"]
  searchD --> tavily["search: TavilyClient.search"]
  discover --> completeD["LiveDeps.complete"]
  completeD --> jsonD["complete_json: DiscoverResult"]
  discover --> groundD["ground_competitors and ground_summary"]
  discover --> route["route_after_discover"]
  route -->|status running and competitors exist| gather["gather_node"]
  route -->|failed or needs a clearer name| stopNode["END"]
  gather --> searchG["LiveDeps.search, three queries each"]
  searchG --> tavily
  gather --> extract["extract_node"]
  extract --> completeE["LiveDeps.complete"]
  completeE --> jsonE["complete_json: ExtractResult"]
  extract --> groundE["ground_profile"]
  extract --> compile["compile_node"]
  compile --> render["render_brief"]
  compile --> wait["interrupt before save"]
  approve["briefing.py: Approve and save"] --> resume["graph.invoke"]
  wait --> approve
  resume --> save["save_node"]
  save --> file["briefs/company-date.md"]
```

Discover searches Tavily for "top competitors," "alternatives," and "official website." The Nebius model, through `complete_json`, returns a `DiscoverResult`. `ground_competitors` keeps at most three names whose source URLs were actually in those hits. If the company is ambiguous, search fails, or no competitor has a real source, `route_after_discover` ends the run.

Gather searches Tavily again for each competitor: pricing, product features, and latest news. It does not call the model. A competitor with no pages stays in the run and is marked not found.

Extract sends each competitor's pages to Nebius as an `ExtractResult`, then `ground_profile` drops any pricing, features, positioning, or news whose URL was not in the hits.

Compile calls `render_brief` and sets the status to waiting for approval. The graph is compiled with `interrupt_before=["save"]`, so `save_node` does not run yet. **Approve and save** sets `approved` and resumes the graph. `save_node` writes `briefs/{company}-{date}.md`.

## Agents

The handout's agents are these functions:

| Handout role | Python | File |
| --- | --- | --- |
| Agent 1, find competitors | `discover_node` | `research/nodes.py` |
| Agent 2, gather pages | `gather_node` | `research/nodes.py` |
| Agent 3, extract the profile | `extract_node` | `research/nodes.py` |
| Orchestrator | `build_graph` and `compile_node` | `research/graph.py`, `research/nodes.py` |

The model prompts are `DISCOVER_SYSTEM` and `EXTRACT_SYSTEM` in `research/search.py`. `LiveDeps.complete` chooses the prompt from the schema name and calls `complete_json` in `research/llm.py`. Tavily is `search` in `research/search.py`. The screen that starts and resumes the graph is `briefing.py`. `app.py` only loads that screen for Vercel.
