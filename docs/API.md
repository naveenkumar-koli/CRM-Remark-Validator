# API reference

Interactive OpenAPI documentation is available at `/docs` while the service is running.

## `GET /api/v1/health`

Returns application, classifier, and GPT suggestion configuration status without forcing the local model to load.

## `GET /api/v1/model/status`

Returns whether local model files are present/loaded and the source that will be used.

## `POST /api/v1/validate`

Request:

```json
{
  "remark": "Customer reviewed the proposal and requested revised pricing.",
  "generate_suggestions": true
}
```

Typical semantic response:

```json
{
  "request_id": "...",
  "remark": "Customer reviewed the proposal and requested revised pricing.",
  "normalized_remark": "Customer reviewed the proposal and requested revised pricing.",
  "classification": "VALID",
  "confidence": 0.84,
  "confidence_is_calibrated": false,
  "reason_code": "SUFFICIENT_SALES_DETAIL",
  "reason": "...",
  "classified_by": "zero_shot_deberta",
  "scores": {
    "valid": 0.84,
    "needs_improvement": 0.12,
    "invalid": 0.04
  },
  "rule_engine": {
    "matched": false,
    "rule_code": null,
    "reason": null
  },
  "suggestions": ["...", "..."],
  "suggestion_source": "gpt_4o",
  "processing_ms": 412.5,
  "timestamp_utc": "2026-08-17T00:00:00Z"
}
```

The example score is illustrative only.

## `POST /api/v1/validate/batch`

Up to 50 remarks per request. Suggestions default to disabled for batch calls to avoid unnecessary external API calls and cost.

```json
{
  "remarks": [
    "Customer interested.",
    "Need to follow up",
    "Customer requested revised pricing."
  ],
  "generate_suggestions": false
}
```

## Error behavior

If a semantic remark reaches the ML layer before the local model is installed, the API returns HTTP 503 with `MODEL_UNAVAILABLE`. Rule-rejected inputs can still be evaluated because they do not require the model.
