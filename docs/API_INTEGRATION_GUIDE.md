# CRM Remark Validator — API Integration Guide

## 1. What It Is

The **CRM Remark Validator API** is an AI-powered service designed to validate, score, and enhance sales remarks in real-time.

In CRM workflows, salespeople often input brief, uninformative, or vague remarks (e.g., *"called customer"*, *"busy"*, *"ok"*). These entries fail to provide actionable sales intelligence and compromise downstream sentiment analysis and reporting. 

This API acts as an automated quality gate that:
- **Evaluates Remark Quality**: Instantly classifies remarks as `VALID`, `NEEDS_IMPROVEMENT`, or `INVALID`.
- **Provides Explanations**: Returns human-readable reasons and programmatic codes explaining why a remark failed or needs detail.
- **Generates Actionable Suggestions**: Produces two professionally written alternative CRM remarks with placeholders for missing details (e.g., `[follow-up date]`).
- **Assists in Real-Time**: Offers live typing assistance including spell checking, missing element prompts (date, outcome, next step), and phrase autocompletion.

---

## 2. What It Involves (Architecture & Pipeline)

The service runs a fast, **3-tier hybrid evaluation pipeline** combining deterministic logic with lightweight on-premise AI models (100% offline capable):

```
Salesperson Input Remark
           │
           ▼
┌────────────────────────────────────────┐
│  Tier 1: High-Confidence Rule Engine   │  < 1 ms
│  - Catches blanks, gibberish ("asdf"), │  (Blocks obvious noise)
│    repeated characters, symbols        │
└──────────────────┬─────────────────────┘
                   │ If not matched
                   ▼
┌────────────────────────────────────────┐
│  Tier 2: Heuristic Filter              │  < 2 ms
│  - Detects phone-only, single words,   │  (Filters structural gaps)
│    isolated follow-ups without context │
└──────────────────┬─────────────────────┘
                   │ If passed
                   ▼
┌────────────────────────────────────────┐
│  Tier 3: Semantic ML Classifier        │  ~20–50 ms
│  - all-MiniLM-L6-v2 (Embedding Scorer) │  (Evaluates business value)
│  - Categorizes: VALID,                 │
│    NEEDS_IMPROVEMENT, or INVALID       │
└──────────────────┬─────────────────────┘
                   │
                   ▼
┌────────────────────────────────────────┐
│  Suggestion Engine                     │  Offline / Cloud
│  - Qwen 3.5 9B GGUF (Local LLM) or     │
│    GPT-4o (Cloud API) or Fallback      │  (Generates 2 tailored sentences)
└──────────────────┬─────────────────────┘
                   │
                   ▼
       Structured JSON Response
```

### Core Technologies
- **Framework**: FastAPI (Python 3.10+) with Uvicorn.
- **Classification**: `sentence-transformers/all-MiniLM-L6-v2` (fast embedding similarity against curated anchor remarks).
- **Suggestion Engine** uses a shared Qwen 3.5 9B GGUF file through `LOCAL_LLM_PATH`. Use an absolute path for the packaged app. OpenAI GPT-4o remains an optional provider when local inference is disabled.
- **Typing Assist**: `pyspellchecker` + vector phrase retrieval for contextual autocompletion.

---

## 3. Endpoints & What to Pass

### Base URL & Common Headers

- **Base URL**: `http://<host>:<port>` (Default local: `http://localhost:8000`)
- **Interactive Documentation**: `http://<host>:<port>/docs` (Swagger UI)

| Header Name | Type | Required | Description |
|---|---|---|---|
| `Content-Type` | `string` | **Yes** | Must be `application/json` for JSON endpoints, or `multipart/form-data` for file uploads. |
| `X-Request-ID` | `string` | Optional | Custom UUID or correlation ID for end-to-end request tracing. Returned in response headers and body. |

---

### Endpoint 1: Single Remark Validation (`POST /api/v1/validate`)

Validates a single remark, assigns a quality score, and optionally generates improved alternative suggestions.

#### Request Payload
```json
{
  "remark": "customer happy with demo, asking price details",
  "generate_suggestions": true
}
```

#### Field Specifications:
| Field | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `remark` | `string` | **Yes** | — | Min: 1 char, Max: 2000 chars, no null bytes (`\x00`). | The raw remark text entered by the salesperson. |
| `generate_suggestions` | `boolean` | No | `true` | `true` or `false` | Set to `true` to receive 2 AI-generated improvements, or `false` to skip suggestion generation for lower latency. |

---

### Endpoint 2: Batch Remark Validation (`POST /api/v1/validate/batch`)

When the user clicks Validate, clear the suggestions on the selected rows and send their current descriptions in one JSON POST. Wait for the response, then render the completed suggestions for each row. Clear each row's results when its description is edited, and abort the previous request when a newer validation starts. Check the row ID, current description, and request before rendering or applying a suggestion.

```javascript
async function validateDescriptions(apiBase, rows, getDescription, updateRow, signal) {
  const submitted = rows.map(({ id, description }) => ({ id, remark: description.trim() }));
  const response = await fetch(`${apiBase}/api/v1/validate/batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ remarks: submitted.map(row => row.remark), generate_suggestions: true }),
    signal
  });
  if (!response.ok) throw new Error(`Validation failed (${response.status})`);
  const batch = await response.json();
  if (signal.aborted) return;

  batch.results.forEach((result, index) => {
    const row = submitted[index];
    if (row && result.remark === row.remark && getDescription(row.id)?.trim() === row.remark) {
      updateRow(row.id, result);
    }
  });
}
```

Call this function with a fresh AbortController signal each time the user validates. If you need early classifications, the same endpoint supports [NDJSON streaming](API.md#progressive-results-in-one-request). Suggestions still arrive only in the final results.

Evaluates multiple remarks in a single network round-trip (e.g., for background sync or table views).

#### Request Payload
```json
{
  "remarks": [
    "Customer interested in enterprise tier.",
    "Call disconnected.",
    "Discussed implementation timeline and scheduled follow-up for Friday."
  ],
  "generate_suggestions": false
}
```

#### Field Specifications:
| Field | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `remarks` | `array[string]` | **Yes** | — | Min: 1 item, Max: 50 items. Each item 1–2000 chars. | List of remarks to validate. |
| `generate_suggestions` | `boolean` | No | `false` | `true` or `false` | Defaults to `false` in batch mode to preserve speed and reduce processing overhead. |

---

### Endpoint 3: Real-Time Typing Assist (`POST /api/v1/assist`)

Designed for debounced keystroke calls (e.g., 300ms–500ms debounce while user is typing in the CRM remark textarea). Provides spell-check, missing context nudges, and autocompletions in a single response.

#### Request Payload
```json
{
  "text": "custmer intrested in demo"
}
```

#### Field Specifications:
| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `text` | `string` | **Yes** | Min: 1 char, Max: 2000 chars | Current text in the input box. |

> **Specialized Sub-endpoints Available:**
> - `POST /api/v1/assist/spell` — Spelling check only.
> - `POST /api/v1/assist/hint` — Missing context hints only (checks for missing outcome, next action, date).
> - `POST /api/v1/assist/complete` — Next phrase suggestions only.

---

### Endpoint 4: Service Health & Diagnostics (`GET /api/v1/health`)

Checks service health, model readiness, and suggestion backend configuration.

No request body or parameters required.

---

## 4. What It Returns

### Single Validation Response (`POST /api/v1/validate`)

#### Example Response (`200 OK`)
```json
{
  "request_id": "9f58dc71-42ab-4de3-9bd5-94f420e6fdf7",
  "remark": "customer happy with demo, asking price details",
  "normalized_remark": "customer happy with demo, asking price details",
  "classification": "NEEDS_IMPROVEMENT",
  "confidence": 0.88,
  "confidence_is_calibrated": false,
  "reason_code": "MISSING_NEXT_ACTION_AND_DATE",
  "reason": "The remark indicates positive customer interest but lacks a concrete next action and timeline.",
  "classified_by": "all_minilm_l6_v2",
  "scores": {
    "valid": 0.08,
    "needs_improvement": 0.88,
    "invalid": 0.04
  },
  "rule_engine": {
    "matched": false,
    "rule_code": null,
    "reason": null
  },
  "suggestions": [
    "Customer expressed satisfaction with the demo and requested pricing details; proposal to be shared by [date].",
    "Completed product walkthrough; customer requested commercial proposal, scheduled follow-up call on [date]."
  ],
  "suggestion_source": "local_llm",
  "processing_ms": 48.2,
  "timestamp_utc": "2026-09-23T16:45:00Z"
}
```

#### Field Definitions:
| Field Name | Type | Value Range / Enums | Description |
|---|---|---|---|
| `request_id` | `string` | UUID / String | Unique request identifier for tracking and debugging. |
| `remark` | `string` | — | Original submitted remark text. |
| `normalized_remark` | `string` | — | Cleaned text (trimmed whitespace, normalized characters). |
| `classification` | `string` | `"VALID"`, `"NEEDS_IMPROVEMENT"`, `"INVALID"` | Primary status of the remark. |
| `confidence` | `float` | `0.0` to `1.0` | Model confidence in the classification decision. |
| `reason_code` | `string` | Standardized enum code | Machine-readable reason (e.g., `TOO_SHORT`, `GIBBERISH`, `SUFFICIENT_SALES_DETAIL`, `MISSING_NEXT_ACTION`). |
| `reason` | `string` | — | Human-friendly explanation that can be shown directly to the salesperson. |
| `classified_by` | `string` | `"rule_engine"`, `"all_minilm_l6_v2"`, `"zero_shot_deberta"` | Which subsystem made the final classification call. |
| `scores` | `object` | `valid`, `needs_improvement`, `invalid` floats | Probability distribution across the three classification categories. |
| `rule_engine` | `object` | `matched: bool`, `rule_code`, `reason` | Details on whether a deterministic rule intercepted the input. |
| `suggestions` | `array[string]` | Exactly 2 items (or empty if disabled) | Actionable, high-quality replacement sentences with `[...]` bracketed placeholders for user-specific values. |
| `suggestion_source` | `string` | `"local_llm"`, `"gpt_4o"`, `"fallback"`, `"clarification"`, `"disabled"` | `fallback` is a source-based edit. `clarification` returns zero rewrites and a notice. |
| `suggestion_notice` | `string` | Varies by input | Render this message beside any suggestions. It explains skipped entries or why no rewrite was available. |
| `processing_ms` | `float` | `>= 0.0` | End-to-end execution time on the server in milliseconds. |
| `timestamp_utc` | `string` | ISO 8601 UTC | Timestamp of the evaluation. |

---

### Typing Assist Response (`POST /api/v1/assist`)

#### Example Response (`200 OK`)
```json
{
  "spell_errors": [
    {
      "word": "custmer",
      "offset": 0,
      "length": 7,
      "suggestions": ["customer"]
    },
    {
      "word": "intrested",
      "offset": 8,
      "length": 9,
      "suggestions": ["interested"]
    }
  ],
  "context_hints": [
    {
      "type": "missing_next_action",
      "message": "Specify the agreed next step (e.g., send quotation, schedule demo).",
      "severity": "warning"
    },
    {
      "type": "missing_date",
      "message": "Add an expected follow-up date or timeframe.",
      "severity": "info"
    }
  ],
  "completions": [
    {
      "text": "interested in scheduling a technical demo with their team next week.",
      "score": 0.89
    }
  ]
}
```

---

### Error Responses & HTTP Status Codes

The API conforms to standard REST HTTP status codes:

| HTTP Status | Error Detail | Meaning & Recommended Handling |
|---|---|---|
| `200 OK` | — | Successful evaluation. |
| `400 Bad Request` | `{"detail": "..."}` | Invalid request (e.g., remark contains null bytes, invalid column in file). Inspect `detail`. |
| `422 Unprocessable Entity` | Pydantic validation errors | Payload missing required fields or constraint violation (e.g. empty string or >2000 chars). |
| `503 Service Unavailable` | `{"detail": "MODEL_UNAVAILABLE"}` | The semantic scoring model is not initialized or model weights are missing. Rule engine fallback still active. |

---

## 5. Recommended Frontend & CRM Integration Flow

### Scenario A: Save/Submit Validation (Validation on Save)
1. User clicks **"Save Remark"** or **"Update Lead"** in the CRM.
2. CRM frontend or backend sends `POST /api/v1/validate` with `generate_suggestions: true`.
3. If `classification === "VALID"`: Proceed with saving directly.
4. If `classification === "NEEDS_IMPROVEMENT"` or `"INVALID"`:
   - Display a non-blocking modal or inline helper box with:
     - The **Reason**: Show `reason` (e.g., *"Remark is missing next steps and timeline"*).
     - **Suggestions**: Render each item in `suggestions` as a clickable card. Clicking a suggestion populates the textarea for quick editing before saving.
     - Option to **"Save Anyway"** (if business logic allows bypass) or **"Edit Remark"**.

### Scenario B: Real-time Typing Assistance (Interactive)
1. Add a `300ms` debounce on the remark textarea `onInput` event.
2. Trigger `POST /api/v1/assist` with the current text.
3. Highlight spelling errors with inline red underlines.
4. Display a lightweight badge below the field showing missing items (e.g., `⚠️ Next action missing` or `ℹ️ Add follow-up date`).

---

## 6. Code Examples

### cURL

```bash
curl -X POST "http://localhost:8000/api/v1/validate" \
  -H "Content-Type: application/json" \
  -d '{
    "remark": "Customer agreed for demo on Monday 11 AM",
    "generate_suggestions": true
  }'
```

### JavaScript / TypeScript (Fetch)

```javascript
async function validateCrmRemark(remarkText) {
  const response = await fetch("http://localhost:8000/api/v1/validate", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Request-ID": crypto.randomUUID()
    },
    body: JSON.stringify({
      remark: remarkText,
      generate_suggestions: true
    })
  });

  if (!response.ok) {
    throw new Error(`Validation failed with status ${response.status}`);
  }

  const result = await response.json();
  console.log(`Status: ${result.classification}, Reason: ${result.reason}`);
  return result;
}
```

### Python (requests)

```python
import requests

def check_remark(remark: str) -> dict:
    url = "http://localhost:8000/api/v1/validate"
    payload = {
        "remark": remark,
        "generate_suggestions": True
    }
    response = requests.post(url, json=payload, timeout=(5, 120))
    response.raise_for_status()
    return response.json()

# Example
data = check_remark("client asked for revised quote by end of week")
print(data["classification"], data["suggestions"])
```
