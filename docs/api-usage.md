# MiMo Content Studio — API Usage Guide

## Overview

MiMo Content Studio uses Xiaomi's **MiMo V2.5** models through an
OpenAI-compatible API. All calls go through the `MiMoClient` wrapper
which handles retries, token tracking, and structured output parsing.

Part of the **100T Token Creator Program** — demonstrating efficient,
large-scale content generation with MiMo V2.5.

---

## Model Reference

### mimo-v2.5-pro
- **Use for:** Research, script writing, SEO analysis, quality assessment
- **Strengths:** Deep reasoning, structured JSON output, long-form writing
- **Default in:** `MiMoClient.chat()` (default model)
- **Max context:** 128K tokens
- **Recommended temperature:** 0.7–1.0 for creative tasks, 0.3–0.5 for analysis

### mimo-v2.5 (Omni)
- **Use for:** Multimodal visual analysis, image description, cross-modal tasks
- **Strengths:** Vision + text understanding in a single model
- **Max context:** 128K tokens (image + text)
- **Recommended temperature:** 0.5–0.8

### mimo-v2-flash
- **Use for:** Lightweight classification, metadata extraction, batch processing
- **Strengths:** Low latency, cost-efficient, high throughput
- **Max context:** 32K tokens
- **Recommended temperature:** 0.3–0.5

### mimo-v2.5-tts
- **Use for:** Standard text-to-speech voiceover generation
- **Input:** Plain text or SSML
- **Output:** Audio file (WAV/MP3)
- **Languages:** English, Chinese, and 20+ others

### mimo-v2.5-tts-voiceclone
- **Use for:** Clone a reference voice for branded/narrated content
- **Input:** Reference audio (3–10s) + text to synthesise
- **Output:** Audio in the cloned voice

### mimo-v2.5-tts-voicedesign
- **Use for:** Design custom voice profiles from text descriptions
- **Input:** Voice description (e.g., "warm female, 30s, British accent")
- **Output:** New voice profile ID for subsequent TTS calls

---

## Making API Calls

### Basic Chat Completion

```python
from src.utils.mimo_client import MiMoClient
from src.config import MiMoConfig

client = MiMoClient(MiMoConfig())

response = client.chat(
    messages=[
        {"role": "system", "content": "You are a content researcher."},
        {"role": "user", "content": "Research the topic: AI in healthcare"},
    ],
    model="mimo-v2.5-pro",
    temperature=0.7,
    max_tokens=4096,
)

print(response.choices[0].message.content)
```

### Structured JSON Output

```python
response = client.chat(
    messages=[
        {"role": "system", "content": "Return your response as valid JSON."},
        {"role": "user", "content": "List 5 facts about quantum computing."},
    ],
    model="mimo-v2.5-pro",
    response_format={"type": "json_object"},
    temperature=0.5,
)
```

### Tool-Calling Loop

```python
tools = [{
    "type": "function",
    "function": {
        "name": "search_web",
        "description": "Search the web for information",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
}]

handlers = {
    "search_web": lambda args: f"Results for: {args}",
}

result, conversation = client.chat_with_tools(
    messages=[{"role": "user", "content": "Find recent AI news"}],
    tools=tools,
    tool_handlers=handlers,
    model="mimo-v2.5-pro",
    max_rounds=5,
)
```

### Streaming

```python
stream = client.chat(
    messages=[{"role": "user", "content": "Write a blog intro"}],
    stream=True,
)

for chunk in stream:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
```

---

## Token Consumption Patterns

### Per-Stage Estimates

| Stage | Model | Est. Input | Est. Output | Total |
|-------|-------|-----------|-------------|-------|
| Research | mimo-v2.5-pro | 800 | 2,500 | 3,300 |
| Script | mimo-v2.5-pro | 3,000 | 4,000 | 7,000 |
| Visual | mimo-v2.5 | 1,500 | 1,200 | 2,700 |
| Voice | mimo-v2.5-tts | — | — | (audio) |
| SEO | mimo-v2.5-pro | 2,000 | 1,500 | 3,500 |
| Quality | mimo-v2.5-pro | 4,000 | 1,000 | 5,000 |
| **Total** | | **11,300** | **10,200** | **~21,500** |

### Cost Estimation

```
Cost = (input_tokens × input_price) + (output_tokens × output_price)
```

For a single article pipeline (~21,500 tokens):
- Adjust rates to your MiMo API pricing tier
- Track via `AnalyticsTracker` which records per-agent costs automatically

### Usage Tracking in Code

```python
from src.pipeline.orchestrator import PipelineOrchestrator

orch = PipelineOrchestrator()
package = orch.run("AI in healthcare", content_type="article")

print(f"Total tokens: {package.total_tokens_used}")
print(f"API calls: {package.total_api_calls}")
print(f"Cost: ${package.total_cost_usd:.4f}")
```

---

## Optimisation Tips

### 1. Use the Right Model for Each Task
- **Don't use mimo-v2.5-pro** for simple classification — use **mimo-v2-flash**
- **Use mimo-v2.5 (Omni)** only when you need multimodal understanding
- Flash is 3–5x cheaper and faster for extraction tasks

### 2. Control Temperature by Task Type
```
Creative writing (scripts, hooks):  temperature = 0.8–1.0
Research & analysis:                temperature = 0.3–0.5
Structured data extraction:         temperature = 0.1–0.3
```

### 3. Minimise Context Windows
- Pass only the necessary research data to the Script agent
- The orchestrator already truncates SEO content to 500 chars per section
- Keep system prompts concise; prefer few-shot examples

### 4. Batch Processing
- Run multiple topics through the pipeline in sequence
- Reuse the `MiMoClient` instance to benefit from connection pooling
- Use `mimo-v2-flash` for parallel lightweight tasks

### 5. Cache Research
- For similar topics, cache and reuse `ResearchTopic` outputs
- Reduces ~3,300 tokens per cached research hit

### 6. Structured Output
- Use `response_format={"type": "json_object"}` to get parseable JSON
- Reduces parsing errors and retry waste
- All agents use Pydantic models for validation after parsing

---

## Configuration Reference

Set these in your `.env` file:

```bash
# Required
MIMO_API_KEY=your_api_key_here
MIMO_BASE_URL=https://api.xiaomimimo.com/v1

# Model overrides (optional)
MIMO_MODEL_PRO=mimo-v2.5-pro
MIMO_MODEL_OMNI=mimo-v2.5
MIMO_MODEL_FLASH=mimo-v2-flash
MIMO_MODEL_TTS=mimo-v2.5-tts
MIMO_MODEL_TTS_CLONE=mimo-v2.5-tts-voiceclone
MIMO_MODEL_TTS_DESIGN=mimo-v2.5-tts-voicedesign

# Generation parameters
TEMPERATURE=1.0
TOP_P=0.95
MAX_COMPLETION_TOKENS=4096

# Retry settings
MAX_RETRIES=3
REQUEST_TIMEOUT=120
```

---

## Error Handling

The `MiMoClient` wraps the OpenAI SDK with tenacity retries:

```
Attempt 1 → fail → wait 2s
Attempt 2 → fail → wait 4s
Attempt 3 → fail → raise exception
```

At the pipeline level, each stage retries up to 2 additional times:
- **Critical stages** (Research, Script): raise `RuntimeError` after exhausting retries
- **Non-critical stages** (Visual, Voice, SEO, Quality): return `None`, stage is skipped

This means a pipeline can still produce a partial `ContentPackage` even
when some agents fail — useful for cost-constrained runs.
