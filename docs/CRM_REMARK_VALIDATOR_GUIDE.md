# CRM Remark Validator — Quick Integration Guide

A simple guide for the team explaining what the validator is, how the user experience works, and how to connect to the API.

---

## 1. What is CRM Remark Validator?

The **CRM Remark Validator** is an AI tool that reviews sales remarks entered in the CRM in real time. 

It ensures that sales representatives record meaningful, high-quality updates (with clear outcomes and next actions) rather than vague single-word notes like *"called"*, *"busy"*, or *"ok"*.

---

## 2. What Does It Do?

When a salesperson types a remark, the validator automatically:
1. **Checks Quality**: Decides if the remark is `VALID`, `NEEDS_IMPROVEMENT`, or `INVALID`.
2. **Explains Why**: Gives a clear, friendly reason (e.g., *"Customer interest is noted, but missing agreed next steps or follow-up date"*).
3. **Provides 2 Ready Suggestions**: Re-writes the remark into 2 professional options with placeholders like `[date]` or `[time]` so the rep doesn't have to start from scratch.

---

## 3. How It Works (The 2-Way Interactive Flow)

The integration works as an interactive feedback loop between the salesperson and the API:

```
[ Sales Rep in CRM ]                                    [ Validator API ]
       │                                                        │
       ├─ 1. Types: "customer liked demo"                       │
       │     Clicks [Validate] ────────────────────────────────►│ POST /api/v1/validate
       │                                                        │
       │◄─── 2. Returns status + 2 suggestions ─────────────────┤
       │     (Status: NEEDS_IMPROVEMENT)                        │
       │                                                        │
       ├─ 3. Rep clicks "Use Suggestion 1"                      │
       │     Input fills with: "... proposal by [date]"         │
       │                                                        │
       ├─ 4. Rep replaces "[date]" with "Friday 3 PM"           │
       │     Clicks [Validate] or [Save] ──────────────────────►│ POST /api/v1/validate
       │                                                        │
       │◄─── 5. Returns VALID ✅ ───────────────────────────────┤
       │                                                        │
       └─ 6. Remark saved to CRM database!
```

---

## 4. The API Endpoint (Just 1 Endpoint Needed!)

To get both the **classification** and the **suggestions**, the team only needs to call **one endpoint**.

### Endpoint Details
- **Method**: `POST`
- **URL**: `http://<host>:<port>/api/v1/validate`
- **Header**: `Content-Type: application/json`

---

### Step A: What You Send (Request)

```json
{
  "remark": "customer happy with demo, asking price details",
  "generate_suggestions": true
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `remark` | `string` | **Yes** | The text entered by the salesperson (1 to 2000 characters). |
| `generate_suggestions` | `boolean` | No (Default: `true`) | Set to `true` to get 2 suggested sentence improvements. |

---

### Step B: What You Get Back (Response)

```json
{
  "classification": "NEEDS_IMPROVEMENT",
  "confidence": 0.88,
  "reason": "The remark indicates interest but lacks a concrete next action and timeline.",
  "suggestions": [
    "Customer expressed satisfaction with the demo and requested pricing details; proposal to be shared by [date].",
    "Completed product walkthrough; customer requested commercial proposal, scheduled follow-up call on [date]."
  ]
}
```

| Field | Values | What it means |
|---|---|---|
| `classification` | `VALID`, `NEEDS_IMPROVEMENT`, or `INVALID` | The verdict on the remark quality. |
| `confidence` | Number (`0.0` to `1.0`) | How confident the model is in the decision. |
| `reason` | Text | Human-friendly explanation to show on screen. |
| `suggestions` | Array of 2 strings | Ready-to-use alternative sentences with `[...]` placeholders. |

---

## 5. Quick Frontend Implementation Example

```javascript
// Function called when rep clicks 'Validate' or moves away from input field
async function validateRemark() {
  const remarkText = document.getElementById("remarkTextarea").value;

  const response = await fetch("http://localhost:8000/api/v1/validate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      remark: remarkText,
      generate_suggestions: true
    })
  });

  const data = await response.json();

  if (data.classification === "VALID") {
    // 1. Show green checkmark — remark is good to save!
    alert("Remark is valid and ready to save.");
  } else {
    // 2. Show reason and suggestions to the user
    showReason(data.reason);
    showSuggestions(data.suggestions); 
  }
}

// When the user clicks a suggestion button, put it directly into the textarea:
function onSelectSuggestion(selectedSentence) {
  document.getElementById("remarkTextarea").value = selectedSentence;
  document.getElementById("remarkTextarea").focus();
}
```

---

## 6. Summary Checklist for Integration

- [ ] Call `POST /api/v1/validate` when user clicks **Validate** or **Save**.
- [ ] If `classification === "VALID"`, proceed with saving the remark.
- [ ] If `classification !== "VALID"`, show the `reason` and display the 2 `suggestions` as clickable options.
- [ ] When a suggestion is clicked, populate the input box so the user can fill in placeholders (like `[date]`) and re-validate.
