# 🚀 MiMo Multi-Agent AI Content Studio

> A production-ready, multi-agent content creation pipeline powered by **Xiaomi MiMo V2.5 API** — combining text generation, vision understanding, audio analysis, speech synthesis, web search, and structured output into a unified workflow.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MiMo API](https://img.shields.io/badge/Powered%20by-MiMo%20V2.5-orange.svg)](https://platform.xiaomimimo.com)

---

## 📖 Overview

MiMo Content Studio is an **AI-powered multi-agent system** that automates the entire content creation pipeline — from research and ideation to script writing, visual asset generation, voice production, and SEO optimization.

Built to showcase the full capabilities of the **Xiaomi MiMo V2.5 API platform**, this system leverages:

| Capability | MiMo Model | Use Case |
|---|---|---|
| 🧠 Deep Reasoning | `mimo-v2.5-pro` | Script writing, content strategy, analysis |
| 👁️ Vision Understanding | `mimo-v2.5` (omni) | Image/video analysis, visual asset curation |
| 🔊 Audio Understanding | `mimo-v2.5` (omni) | Podcast/video transcription, audio analysis |
| 🗣️ Speech Synthesis | `mimo-v2.5-tts` | Voiceover production, narration |
| 🎭 Voice Cloning | `mimo-v2.5-tts-voiceclone` | Custom voice profiles |
| 🎨 Voice Design | `mimo-v2.5-tts-voicedesign` | Unique character voices |
| 🔍 Web Search | Built-in tool | Real-time research, trend analysis |
| ⚡ Fast Processing | `mimo-v2-flash` | Bulk processing, quick summaries |
| 🔧 Function Calling | All models | Tool integration, structured workflows |
| 📊 Structured Output | All models | JSON schemas, data extraction |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    MiMo Content Studio                    │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────────┐ │
│  │ Research  │→│ Script   │→│ Visual   │→│ Voice   │ │
│  │ Agent     │  │ Agent    │  │ Agent    │  │ Agent   │ │
│  └──────────┘  └──────────┘  └──────────┘  └─────────┘ │
│       ↓              ↓             ↓            ↓       │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────────┐ │
│  │ SEO      │  │ Quality  │  │ Analytics│  │ Export  │ │
│  │ Agent    │  │ Agent    │  │ Dashboard│  │ Module  │ │
│  └──────────┘  └──────────┘  └──────────┘  └─────────┘ │
│                                                          │
├─────────────────────────────────────────────────────────┤
│              MiMo API Layer (OpenAI Compatible)          │
│  ┌─────────────────────────────────────────────────────┐ │
│  │  mimo-v2.5-pro │ mimo-v2.5 │ mimo-v2-flash │ TTS   │ │
│  └─────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/yourusername/mimo-content-studio.git
cd mimo-content-studio
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your MiMo API key
```

### 3. Run

```bash
# Generate a complete content package
python -m src.main --topic "AI in Healthcare 2026" --style educational

# Run the interactive dashboard
streamlit run src/dashboard/app.py

# Run batch processing
python -m src.main --batch topics.txt --output ./output/
```

---

## 📁 Project Structure

```
mimo-content-studio/
├── src/
│   ├── agents/              # AI Agent implementations
│   │   ├── base.py          # Base agent with MiMo API client
│   │   ├── research.py      # Web search + trend analysis
│   │   ├── script.py        # Content script generation
│   │   ├── visual.py        # Image/video analysis
│   │   ├── voice.py         # TTS + voice cloning
│   │   ├── seo.py           # SEO optimization
│   │   └── quality.py       # Quality assurance
│   ├── pipeline/            # Orchestration
│   │   └── orchestrator.py  # Multi-agent workflow
│   ├── models/              # Data models
│   │   └── schemas.py       # Pydantic schemas
│   ├── utils/               # Utilities
│   │   ├── mimo_client.py   # MiMo API wrapper
│   │   └── analytics.py     # Usage tracking
│   ├── dashboard/           # Streamlit dashboard
│   │   └── app.py
│   ├── cli.py               # CLI interface
│   └── main.py              # Entry point
├── tests/                   # Test suite
├── docs/                    # Documentation
├── examples/                # Example outputs
├── scripts/                 # Utility scripts
└── assets/                  # Static assets
```

---

## 🔥 API Consumption Profile

This project is designed for **high-throughput API consumption**, making it ideal for demonstrating serious MiMo API usage:

| Phase | Model | Est. Tokens/Run | Calls/Run |
|---|---|---|---|
| Research | mimo-v2.5-pro + web search | ~50K input + 20K output | 10-15 |
| Script Writing | mimo-v2.5-pro (deep thinking) | ~100K input + 50K output | 5-8 |
| Visual Analysis | mimo-v2.5 (omni/vision) | ~200K input + 30K output | 20-50 |
| Voice Production | mimo-v2.5-tts series | ~10K input | 10-30 |
| SEO Optimization | mimo-v2.5-pro + flash | ~30K input + 15K output | 5-10 |
| Quality Check | mimo-v2.5-pro | ~40K input + 10K output | 3-5 |
| **Total per run** | — | **~430K input + 125K output** | **53-118** |

With batch processing (10 topics), a single session can consume **5M+ tokens**.

---

## 🛠️ Configuration

### Environment Variables

```env
MIMO_API_KEY=your_api_key_here
MIMO_BASE_URL=https://api.xiaomimimo.com/v1
MIMO_MODEL_PRO=mimo-v2.5-pro
MIMO_MODEL_OMNI=mimo-v2.5
MIMO_MODEL_FLASH=mimo-v2-flash
MIMO_MODEL_TTS=mimo-v2.5-tts
MIMO_MODEL_TTS_CLONE=mimo-v2.5-tts-voiceclone
MIMO_MODEL_TTS_DESIGN=mimo-v2.5-tts-voicedesign
```

### Advanced Configuration

See [`docs/configuration.md`](docs/configuration.md) for detailed configuration options.

---

## 📊 Analytics Dashboard

The built-in Streamlit dashboard tracks:

- **Token Usage**: Real-time consumption across all models
- **Agent Performance**: Response times, success rates
- **Cost Analysis**: Per-phase and per-model cost breakdown
- **Pipeline Progress**: Visual workflow tracking
- **Quality Metrics**: Content quality scores

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest tests/ --cov=src --cov-report=html

# Run specific test suite
pytest tests/test_agents.py -v
```

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

- [Xiaomi MiMo](https://mimo.xiaomi.com/) for the powerful AI models
- [MiMo API Platform](https://platform.xiaomimimo.com/) for the comprehensive API
- Built as part of the **Xiaomi MiMo Orbit 100T Token Creator Incentive Plan**
