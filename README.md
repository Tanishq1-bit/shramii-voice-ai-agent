# Shramii Voice AI Agent

An AI voice agent that handles customer calls about scheduled home-appliance repair visits. The customer presses a key (confirm, reschedule, cancel) and speaks freely; the agent understands the request, answers common questions from a FAQ knowledge base, updates the visit, and escalates to a human when it should not guess.

## Why this exists

Service companies burn support hours on repetitive visit-confirmation calls. Most of those calls are simple: confirm, move the slot, or ask a standard question. This agent automates the simple majority and routes everything ambiguous or risky to a human instead of improvising.

## What it does

- Routes each call through a LangGraph workflow based on key press and transcript
- Extracts structured details from free-form speech using an LLM with a Pydantic schema
- Answers common questions using RAG over a FAQ file (ChromaDB + local FastEmbed embeddings, no embedding API key)
- Updates visit records in PostgreSQL
- Logs call outcomes to MongoDB
- Escalates to a human for vague requests, full slots, safety issues (e.g. burning smell), and unknown repair costs
- Honors opt-out requests ("do not call me again")

## Architecture

```mermaid
flowchart TD
    A[Customer call: key press + transcript] --> B{Router}
    B -->|Invalid key| C[invalid_key]
    B -->|No answer| D[no_answer]
    B -->|Opt out| E[opt_out]
    B -->|Valid request| F[Detail extraction agent]
    F --> G[FAQ retrieval - ChromaDB]
    G --> H{Decision agent}
    H -->|Clear and safe| I[Confirm / reschedule / cancel]
    H -->|Vague, full slot, safety, unknown cost| J[Human handoff]
    I --> K[(PostgreSQL: visits)]
    J --> K
    I --> L[(MongoDB: call logs)]
    J --> L
```

## Tech stack

| Layer | Choice |
| --- | --- |
| Agent orchestration | LangGraph |
| LLM | Groq via LangChain |
| Structured extraction | Pydantic |
| Embeddings | FastEmbed (local) |
| Vector store | ChromaDB |
| Relational data | PostgreSQL |
| Call logs | MongoDB |

## Project structure

```
shramii-voice-ai-agent/
├── main.py                  # Builds and runs the LangGraph workflow
├── test_cases.py            # Scenario tests with expected outcomes
├── test_langsmith.py        # LangSmith tracing check
├── requirements.txt
├── app/
│   ├── agents.py            # Router, extraction, FAQ, decision agents
│   ├── state.py             # Graph state and extraction schema
│   ├── rag.py               # FAQ chunking, embeddings, Chroma store
│   ├── db.py                # PostgreSQL and MongoDB access
│   └── data.py              # Technicians, visits, waiting list
└── data/
    ├── faq.txt              # FAQ knowledge base for RAG
    └── finetune_samples.jsonl
```

## Setup

```bash
git clone https://github.com/Tanishq1-bit/shramii-voice-ai-agent.git
cd shramii-voice-ai-agent
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your own values:

```
GROQ_API_KEY=
DATABASE_URL=
MONGO_URI=
```

`.env` is gitignored. Never commit real keys.

## Run

```bash
python main.py
```

## Tests

```bash
python test_cases.py
```

Eight scenarios covering the paths that matter:

| Scenario | Expected outcome |
| --- | --- |
| Wrong key pressed | `invalid_key` |
| No answer | `no_answer` |
| Unavailable after confirming | `reschedule` |
| Vague preferred time | `human` |
| Requested slot is full | `human` |
| Burning smell reported | `human` |
| Unknown repair cost | `human` |
| Do not call again | `opt_out` |

Current result: **8/8 passed**.

## Design decisions

- **Escalate instead of guessing.** Vague timing, full slots, safety complaints, and pricing questions go to a human. A wrong automated answer costs more than a handoff.
- **Local embeddings.** FastEmbed runs on-device, so FAQ retrieval needs no extra API key and adds no per-call cost.
- **Two databases, two jobs.** PostgreSQL holds structured visit data that needs consistency; MongoDB holds flexible call logs.
- **Structured extraction.** The LLM output is forced into a Pydantic schema before any decision is made, so downstream logic never parses free text.

## Limitations

- Telephony and speech-to-text are simulated with key press + transcript input
- FAQ answers are limited to what is in `data/faq.txt`
- Slot availability comes from sample data in `app/data.py`

## Future work

- Connect a real telephony provider and streaming speech-to-text
- Fine-tune extraction on `data/finetune_samples.jsonl`
- Add LangSmith evaluation over the test scenarios
