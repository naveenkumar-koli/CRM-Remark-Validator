# CRM Remark Quality Validator

> **AI-powered CRM remark validation API** — validates, scores, and improves sales remarks before they reach analytics. Built for integration with CRM platforms like Humanet.

---

## What It Does

When a salesperson types a CRM remark, the validator:

1. **Classifies** it → `VALID` / `NEEDS_IMPROVEMENT` / `INVALID`
2. **Explains why** → human-readable reason
3. **Offers two suggestions** that preserve the remark’s facts, uncertainty, and speaker
4. **Uses wording notes** if the input has no readable text to edit

The local configuration runs offline after setup.

---

## Live Pipeline

```
Salesperson types remark
        │
        ▼
  Rule Engine          ← blocks obvious garbage (blank, "asdf", "n/a")
        │
        ▼
  Heuristic Filter     ← catches phone numbers, follow-up-only, short actions
        │
        ▼
  all-MiniLM-L6-v2    ← semantic similarity vs curated CRM anchor examples
  (Sentence Transformer)    → VALID / NEEDS_IMPROVEMENT / INVALID
        │
        ▼
  Remark editor      ← copy edits, verified model rewrites, or wording notes
        │
        ▼
  FastAPI Response     ← JSON with classification + reason + suggestions
```

---

## Models Used

| Model | Purpose | Size | Offline? |
|---|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | Semantic classification | ~90 MB | ✅ Yes |
| `Qwen3.5-9B-UD-Q4_K_XL.gguf` | Suggestion generation | ~6 GB | ✅ Yes |

> **GPT-4o** is supported as an optional suggestion source. Leave `OPENAI_API_KEY` blank to use the local Qwen model only (recommended).

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Service health + model status |
| `POST` | `/api/v1/validate` | Single remark validation + suggestions |
| `POST` | `/api/v1/validate/batch` | Batch validation (up to 50 remarks) |
| `POST` | `/api/v1/validate/file` | Bulk Excel/CSV file validation |
| `POST` | `/api/v1/assist/hint` | Clarification prompts while typing |
| `POST` | `/api/v1/assist/complete` | Source-based copy edits while typing |
| `POST` | `/api/v1/assist/spell` | Spell check only |
| `POST` | `/api/v1/assist` | Combined: spell + hints + completions |
| `GET` | `/docs` | Swagger UI |
| `GET` | `/redoc` | ReDoc API docs |

### Quick Example

**Request:**
```http
POST /api/v1/validate
Content-Type: application/json

{
  "remark": "cust reqested demo for finance team nxt week",
  "generate_suggestions": true
}
```

**Response:**
```json
{
  "suggestions": [
    "The customer requested a demonstration for the finance team next week.",
    "Customer asked for a demo for the finance team next week."
  ],
  "suggestion_source": "fallback"
}
```

---

## Setup (Windows — Recommended)

### Prerequisites

- **Python 3.11+** (3.13 recommended)
- **~3 GB disk space** (for models)
- No GPU needed — runs on CPU

---

### Step 1 — Clone the repository

```bat
git clone https://github.com/your-username/crm_remark_validator.git
cd crm_remark_validator
```

---

### Step 2 — Create virtual environment and install dependencies

```bat
setup_windows_cpu.bat
```

This script:
1. Creates `.venv` using Python
2. Upgrades pip
3. Installs CPU PyTorch
4. Installs all project requirements

**Or manually:**

```bat
python -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

---

### Step 3 — Configure environment

```bat
copy .env.example .env
```

Open `.env` and set the **GGUF model path** (see Step 4).

---

### Step 4 — Download the models

#### Model 1 — Sentence Transformer (classifier, ~90 MB)

```bat
.venv\Scripts\python.exe scripts\download_model.py
```

This downloads `sentence-transformers/all-MiniLM-L6-v2` into `models/all-MiniLM-L6-v2/`.

#### Model 2 — Shared Qwen 3.5 9B GGUF

Set `LOCAL_LLM_PATH` in `.env` to the existing shared file. This relative path works when the `Qwen` folder is next to the project. Use an absolute path if you run the packaged executable. [Qwen 3.5 9B GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/blob/main/Qwen3.5-9B-UD-Q4_K_XL.gguf)

```env
LOCAL_LLM_ENABLED=true
LOCAL_LLM_PATH=../Qwen/Qwen3.5-9B-UD-Q4_K_XL.gguf
```

---

### Step 5 — Start the server

```bat
start.bat
```

Open in browser:

| URL | Purpose |
|---|---|
| http://127.0.0.1:8000 | Web UI |
| http://127.0.0.1:8000/docs | Swagger API docs |
| http://127.0.0.1:8000/api/v1/health | Health check |

---

## Setup (Linux / macOS)

```bash
git clone https://github.com/your-username/crm_remark_validator.git
cd crm_remark_validator
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python scripts/download_model.py
# Set LOCAL_LLM_PATH in .env to the shared Qwen GGUF
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

---

## Project Structure

```
crm_remark_validator/
├── app/
│   ├── main.py                     ← FastAPI app + startup
│   ├── config.py                   ← all settings (pydantic-settings)
│   ├── api/
│   │   └── routes.py               ← all API endpoints
│   ├── models/
│   │   └── schemas.py              ← request/response Pydantic models
│   ├── services/
│   │   ├── validation_service.py   ← 3-tier pipeline orchestrator
│   │   ├── rule_engine.py          ← Tier 1: deterministic rules
│   │   ├── heuristic_filter.py     ← Tier 2: structural heuristics
│   │   ├── semantic_scorer.py      ← Tier 3: MiniLM cosine classifier
│   │   ├── suggestion_service.py   ← Qwen GGUF / GPT-4o / fallback
│   │   ├── local_llm_service.py    ← Local GGUF model wrapper
│   │   ├── typing_assist_service.py← spell + hints + completions
│   │   ├── preprocessing.py        ← text normalization
│   │   └── classifier.py           ← DeBERTa (disabled, kept for future)
│   ├── data/
│   │   ├── rules.json              ← INVALID phrase lists
│   │   └── crm_phrase_bank.json    ← completion suggestions bank
│   ├── templates/
│   │   └── index.html              ← Web UI
│   └── static/                     ← CSS + JS for Web UI
├── models/                         ← model files (git-ignored)
│   └── .gitkeep
├── scripts/
│   ├── download_model.py           ← downloads MiniLM model
│   ├── smoke_test.py               ← quick API smoke test
│   └── evaluate_poc.py             ← accuracy evaluation
├── tests/                          ← pytest unit + API tests
├── docs/
│   └── pipeline_guide.md           ← detailed pipeline documentation
├── sample_data/                    ← example CSV/Excel files
├── .env.example                    ← config template (copy to .env)
├── requirements.txt
├── requirements-dev.txt
├── setup_windows_cpu.bat
├── start.bat
├── start.sh
└── Dockerfile
```

---

## Configuration Reference

All settings are in `.env`. Key options:

| Variable | Default | Description |
|---|---|---|
| `HOST` | `127.0.0.1` | Server host |
| `PORT` | `8000` | Server port |
| `LOCAL_LLM_ENABLED` | `true` | Use Qwen GGUF for suggestions |
| `LOCAL_LLM_PATH` | `../Qwen/Qwen3.5-9B-UD-Q4_K_XL.gguf` | Shared GGUF file path |
| `ENABLE_GPT_SUGGESTIONS` | `true` | Master switch for suggestion service |
| `OPENAI_API_KEY` | _(blank)_ | Optional — leave blank for offline mode |
| `MAX_REMARK_CHARS` | `2000` | Max input length |
| `LOG_REMARK_TEXT` | `false` | Set `true` to log remark text (dev only) |
| `MODEL_AUTO_DOWNLOAD` | `false` | Auto-download MiniLM if not present |

---

## Remark suggestions

When enabled, the validator selects up to two rewrites from verified GGUF drafts and local copy edits. It prefers a grammatical correction and a distinct way to phrase the remark. It checks amounts, references, uncertainty, conditions, and the writer's point of view against the original. It retries when the drafts lack sufficient variety and displays wording notes when no distinct rewrite can be verified.

Rewrites are shown after validation finishes. Within one remark, readable English entries are combined into one paragraph per option, with recognized row labels and list markers removed. The validator shows a notice when it skips non-English or unreadable entries. A remark with no usable English returns the notice and zero suggestions. Structured notes can use source-based rewrites, and the configured local model drafts open-ended rewrites. Use `LOCAL_LLM_THREADS` to tune CPU inference. OpenAI is available only when local mode is explicitly disabled and an API key is configured.

---

## Classification Logic

| Layer | What it catches | Result |
|---|---|---|
| Rule Engine | Blank, `"n/a"`, `"asdf"`, numbers only | `INVALID` — confidence 1.0 |
| Heuristic Filter | Phone numbers, email only, `"follow up"`, `"called client"` | `INVALID` or `NEEDS_IMPROVEMENT` — confidence 0.90–0.95 |
| Semantic Scorer | Everything else — cosine similarity vs anchor examples | `VALID` / `NEEDS_IMPROVEMENT` / `INVALID` |

### Example Results

| Remark | Classification | Reason |
|---|---|---|
| `"need to followup"` | NEEDS_IMPROVEMENT | Follow-up only — missing topic, date, outcome |
| `"spoke with client about pricing"` | NEEDS_IMPROVEMENT | Action recorded but no outcome or next step |
| `"Customer confirmed budget, demo scheduled for Friday"` | VALID | Contains outcome, topic, and date |
| `"asdf"` | INVALID | Keyboard gibberish |
| `"hung up"` | INVALID | Bare call disposition |

---

## CRM Integration (e.g. Humanet)

Call `/api/v1/assist/hint` while user is typing (debounced ~400ms) for live nudges.  
Call `/api/v1/validate` on remark save for final classification + suggestions.

```
Humanet sends:  { "remark": "...", "generate_suggestions": true }
We return:      classification + reason + 2 improved sentences
```

---

## Running Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Smoke test (server must be running):

```bash
python scripts/smoke_test.py
```

---

## Production Notes

- Run with `--workers 1` — each worker loads the full model into RAM
- The Qwen GGUF model loads on the first suggestion request that needs it
- The MiniLM classifier loads lazily on first semantic validation
- `LOG_REMARK_TEXT=false` — customer text is never written to logs
- Set `CORS_ORIGINS` to your frontend domain in production

---

## Tech Stack

| Component | Library |
|---|---|
| Web framework | FastAPI + Uvicorn |
| Semantic classifier | sentence-transformers |
| Local LLM | llama-cpp-python (Qwen 3.5 9B GGUF) |
| Optional LLM | OpenAI GPT-4o |
| Config | pydantic-settings |
| Spell check | pyspellchecker |
| Batch files | pandas + openpyxl |
