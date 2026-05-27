# MiMo Content Studio — Architecture

## Overview

MiMo Content Studio is an AI-powered multi-agent content production pipeline
built on Xiaomi's **MiMo V2.5** model family. It researches, writes, and
packages publish-ready content — articles, video scripts, podcasts, social
posts, and newsletters — with voice synthesis, SEO optimisation, and automated
quality assessment.

The system participates in Xiaomi's **100T Token Creator Program**, leveraging
MiMo V2.5 models to demonstrate large-scale, token-efficient content
generation workflows.

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    CLI / Python API                         │
│              PipelineOrchestrator.run()                     │
└──────────────────────────┬──────────────────────────────────┘
                           │
         ┌─────────────────┼─────────────────┐
         ▼                 ▼                  ▼
   ┌──────────┐    ┌──────────────┐   ┌──────────────┐
   │  Config  │    │  Analytics   │   │  MiMoClient  │
   │  Module  │    │  Tracker     │   │  (OpenAI SDK)│
   └──────────┘    └──────────────┘   └──────┬───────┘
                                             │
                                    ┌────────▼────────┐
                                    │  Xiaomi MiMo    │
                                    │  API Gateway    │
                                    │  (V2.5 Models)  │
                                    └─────────────────┘
```

---

## Agent Pipeline (DAG)

The pipeline is a directed acyclic graph of six specialised agents:

```
              ┌───────────┐
              │  Research  │  ← Critical (mimo-v2.5-pro)
              └─────┬─────┘
                    │
              ┌─────▼─────┐
              │   Script   │  ← Critical (mimo-v2.5-pro)
              └─────┬─────┘
                    │
           ┌────────┴────────┐        ← Parallel execution
           │                 │
     ┌─────▼─────┐    ┌─────▼─────┐
     │  Visual    │    │   Voice   │  ← Non-critical
     │(mimo-v2.5)│    │(tts/tts-  │
     └─────┬─────┘    │ voiceclone│
           │          └─────┬─────┘
           └────────┬───────┘
              ┌─────▼─────┐
              │    SEO     │  ← Non-critical (mimo-v2.5-pro)
              └─────┬─────┘
                    │
              ┌─────▼─────┐
              │  Quality   │  ← Non-critical (mimo-v2.5-pro)
              └───────────┘
```

**Critical agents** (Research, Script) abort the pipeline on failure.
**Non-critical agents** (Visual, Voice, SEO, Quality) are retried then
skipped gracefully, allowing partial content packages to be delivered.

---

## Component Descriptions

### PipelineOrchestrator (`src/pipeline/orchestrator.py`)
- Entry point for the full content pipeline
- Manages stage ordering, parallel execution, and retry logic
- Delegates to six specialised agents
- Exports `ContentPackage` as JSON

### Agents (`src/agents/`)

| Agent | File | Model | Purpose |
|-------|------|-------|---------|
| ResearchAgent | `research.py` | mimo-v2.5-pro | Gather facts, sources, trends for a topic |
| ScriptAgent | `script.py` | mimo-v2.5-pro | Write structured content scripts |
| VisualAgent | `visual.py` | mimo-v2.5 | Analyse and suggest visual assets |
| VoiceAgent | `voice.py` | mimo-v2.5-tts / tts-voiceclone | Generate voiceover audio |
| SEOAgent | `seo.py` | mimo-v2.5-pro | Optimise metadata, keywords, tags |
| QualityAgent | `quality.py` | mimo-v2.5-pro | Score and approve/reject content |

All agents inherit from `BaseAgent` (`src/agents/base.py`), which provides
a standard `run()` interface and shared `MiMoClient` access.

### MiMoClient (`src/utils/mimo_client.py`)
- Thin wrapper around the **OpenAI Python SDK** pointing at Xiaomi's
  OpenAI-compatible API gateway
- Built-in retry with exponential backoff (tenacity)
- Token usage tracking per session and per agent
- Multi-turn tool-calling loop (`chat_with_tools`)

### Data Models (`src/models/schemas.py`)
- Pydantic v2 models for all data structures
- `ResearchTopic`, `ContentScript`, `VisualAsset`, `VoiceOutput`,
  `SEOResult`, `QualityReport`, `ContentPackage`
- `AgentMetrics` and `PipelineMetrics` for analytics

### Analytics (`src/utils/analytics.py`)
- Tracks per-agent and aggregate metrics
- Records: token counts, API calls, durations, costs
- Persists reports to the output directory

### Configuration (`src/config.py`)
- Environment-driven via `.env` file (python-dotenv)
- Two dataclasses: `MiMoConfig` (API/model settings) and
  `PipelineConfig` (orchestration defaults)

---

## Data Flow

```
User request (topic, content_type, style)
         │
         ▼
PipelineOrchestrator.run()
         │
         ├── 1. ResearchAgent.run(topic)
         │       → ResearchTopic { key_facts, sources, trends, ... }
         │
         ├── 2. ScriptAgent.run(research, type, tone)
         │       → ContentScript { hook, sections[], conclusion, CTA }
         │
         ├── 3a. VisualAgent.run(visual_items)     ┐
         │        → VisualAsset[]                   │ parallel
         ├── 3b. VoiceAgent.run(voice_script)       ┘
         │        → VoiceOutput[]
         │
         ├── 4. SEOAgent.run(script + visuals)
         │       → SEOResult { keywords, tags, score }
         │
         ├── 5. QualityAgent.run(package)
         │       → QualityReport { scores, approved }
         │
         ▼
ContentPackage (JSON serialised)
```

---

## Model Usage Strategy

MiMo V2.5 models are selected by task complexity:

- **mimo-v2.5-pro** — Heavy reasoning: research, script writing, SEO
  analysis, quality assessment. Used for all agents requiring deep
  comprehension and structured output.
- **mimo-v2.5 (omni)** — Multimodal tasks: visual asset analysis and
  description. Handles image understanding alongside text.
- **mimo-v2-flash** — Lightweight / latency-sensitive tasks: simple
  classification, metadata extraction. Cost-efficient for high-volume
  batch processing.
- **mimo-v2.5-tts** — Standard text-to-speech voiceover generation.
- **mimo-v2.5-tts-voiceclone** — Clone a reference voice for branded
  content. Part of the 100T Token Creator showcase.
- **mimo-v2.5-tts-voicedesign** — Design custom voice profiles from
  descriptions (age, accent, tone).

---

## Scalability Considerations

### Concurrency
- Visual and Voice stages run in parallel via `asyncio.create_task`
- `PipelineConfig.max_concurrent_agents` controls the global limit
- Multiple pipelines can run concurrently for batch processing

### Token Budget
- Each agent call is bounded by `max_completion_tokens` (default 4096)
- The `AnalyticsTracker` monitors cumulative token usage
- For the **100T Token Creator Program**, the studio can scale to
  thousands of content pieces per day within token allocations

### Fault Tolerance
- Every stage retries up to `MAX_STAGE_RETRIES` (2) times with
  exponential backoff
- Non-critical failures are logged and skipped; partial packages are
  still valid and exportable
- Critical failures (Research, Script) abort early to avoid wasting
  downstream tokens

### Horizontal Scaling
- The studio is stateless between runs; scale by running multiple
  instances behind a task queue (Celery, RQ, etc.)
- Output directory and analytics can be backed by S3 / GCS for
  multi-instance deployments

### Cost Optimisation
- Use `mimo-v2-flash` for classification and simple extraction tasks
- Cache research results to avoid redundant API calls for similar topics
- Batch related topics through a single pipeline session to amortise
  setup overhead
