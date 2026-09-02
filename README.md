# CRM Remark Quality Validator

> **AI-powered CRM remark validation API** — validates, scores, and improves sales remarks before they reach analytics. Built for integration with CRM platforms like Humanet.

---

## What It Does

When a salesperson types a CRM remark like `"customer happy with demo"`, this validator:

1. **Classifies** it → `VALID` / `NEEDS_IMPROVEMENT` / `INVALID`
2. **Explains why** → human-readable reason
3. **Suggests 2 improved CRM sentences** → ready to use
4. **Detects missing fields** → date, next action, outcome

All in **< 3 seconds**, fully **offline** (no internet needed after setup).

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
  Qwen 2.5-3B GGUF    ← generates 2 improved professional CRM sentences
  (Local LLM, offline)
        │
        ▼
  FastAPI Response     ← JSON with classification + reason + suggestions
```

---

## Models Used

| Model | Purpose | Size | Offline? |
|---|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | Semantic classification | ~90 MB | ✅ Yes |
| `Qwen2.5-3B-Instruct` (GGUF Q4) | Suggestion generation | ~2 GB | ✅ Yes |

> **GPT-4o** is supported as an optional suggestion source. Leave `OPENAI_API_KEY` blank to use the local Qwen model only (recommended).

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Service health + model status |
| `POST` | `/api/v1/validate` | Single remark validation + suggestions |
| `POST` | `/api/v1/validate/batch` | Batch validation (up to 50 remarks) |
| `POST` | `/api/v1/validate/file` | Bulk Excel/CSV file validation |
| `POST` | `/api/v1/assist/hint` | Real-time missing-field nudges (while typing) |
| `POST` | `/api/v1/assist/complete` | Sentence completions while typing |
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
  "remark": "customer happy with demo, asking price details",
  "generate_suggestions": true
}
```

**Response:**
```json
{
  "classification": "INVALID",
  "confidence": 0.95,
  "reason_code": "TOO_VAGUE",
  "reason": "The remark is too short to capture a meaningful customer interaction or outcome.",
  "suggestions": [
    "Customer confirmed interest in the demo and requested pricing details; proposal to be sent by [follow-up date].",
    "Spoke with the contact to understand their requirements better and schedule a demo session."
  ],
  "suggestion_source": "fallback",
  "processing_ms": 1738.0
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

#### Model 2 — Qwen 2.5-3B GGUF (suggestions, ~2 GB)

Download manually from Hugging Face:

👉 **[Download qwen2.5-3b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf)**

Save it to the `models/` folder inside the project:

```
crm_remark_validator/
└── models/
    ├── all-MiniLM-L6-v2/        ← auto-downloaded
    └── qwen2.5-3b-instruct-q4_k_m.gguf   ← manually downloaded
```

Then update `.env`:

```env
LOCAL_LLM_PATH=models/qwen2.5-3b-instruct-q4_k_m.gguf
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
# Download GGUF model manually and place in models/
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
│   │   ├── local_llm_service.py    ← Qwen 2.5-3B GGUF wrapper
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
| `LOCAL_LLM_PATH` | `models/qwen2.5...gguf` | Path to GGUF model file |
| `ENABLE_GPT_SUGGESTIONS` | `true` | Master switch for suggestion service |
| `OPENAI_API_KEY` | _(blank)_ | Optional — leave blank for offline mode |
| `MAX_REMARK_CHARS` | `2000` | Max input length |
| `LOG_REMARK_TEXT` | `false` | Set `true` to log remark text (dev only) |
| `MODEL_AUTO_DOWNLOAD` | `false` | Auto-download MiniLM if not present |

---

## Suggestion Priority Chain

```
Priority 1 → Qwen 2.5-3B GGUF (local, offline, free)
Priority 2 → GPT-4o via OpenAI API (if OPENAI_API_KEY is set)
Priority 3 → Static template fallback (always works, no model needed)
```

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
- The Qwen GGUF model loads lazily on first suggestion request (~5–8s first time)
- The MiniLM classifier loads lazily on first semantic validation
- `LOG_REMARK_TEXT=false` — customer text is never written to logs
- Set `CORS_ORIGINS` to your frontend domain in production

---

## Tech Stack

| Component | Library |
|---|---|
| Web framework | FastAPI + Uvicorn |
| Semantic classifier | sentence-transformers |
| Local LLM | llama-cpp-python (Qwen 2.5-3B GGUF) |
| Optional LLM | OpenAI GPT-4o |
| Config | pydantic-settings |
| Spell check | pyspellchecker |
| Batch files | pandas + openpyxl |
