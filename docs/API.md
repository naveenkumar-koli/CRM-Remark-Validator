# API reference

> **Looking for the team integration guide?** See the full [API Integration Guide](file:///c:/Users/Admin/PycharmProjects/crm_remark_validator/docs/API_INTEGRATION_GUIDE.md) for request/response schemas, pipeline architecture, typing assist, and frontend code snippets.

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

`suggestions` contains up to two paste-ready English rewrites when enabled. For a multiline remark, each option is one paragraph containing the readable English entries in order. Recognized row, letter, and list labels are removed. Separate remarks in a batch retain separate results.

`suggestion_notice` contains a display message when unsupported language or unreadable text was skipped, or when no rewrite is available. Show it beside any approved options. `clarification` returns an empty suggestions list and a notice. `disabled` returns an empty list and no notice. Bind apply actions to the submitted remark and CRM row ID.

The file validation export includes `Suggestion Source` beside the two suggestion columns. When suggestions are requested, the export also includes `Suggestion Notice`.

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

## Progressive results in one request

Send `Accept: application/x-ndjson` to the existing `POST /api/v1/validate` or `POST /api/v1/validate/batch` route. Send the same JSON body and set `generate_suggestions` to `true` to request rewrites. Requests without this Accept header still receive the existing JSON response.

Read the response body as it arrives and parse one JSON object per newline. Batch events use the zero-based index of the submitted remarks. The single route uses index 0.

| Event | How to use it |
| --- | --- |
| `classification` | Render the classification. Its `result.suggestions` is empty. The batch route sends this event for every row before generating rewrites. |
| `result` | Render the completed row and its suggestions. The batch route emits these events after all rows finish. The fields match the JSON validation response. |
| `complete` | End of the request, with `count` and total `processing_ms`. |
| `heartbeat` | Keepalive while rewrites are running. It can be ignored by the UI. |
| `error` | Terminal failure with `status` and `message`. After transmission starts, failures arrive in the stream. |

Bind apply actions to the submitted remark and row ID. Discard responses when the row has changed or a newer validation has started. Display rewrites from `result` events. `clarification` entries are display-only.

HumaNET can use the default JSON response to show completed results together after one button click. For callers that stream early classifications through a server or reverse proxy, forward the response body as it arrives and disable buffering for this route.

An unchanged remark can reuse a verified pair for up to five minutes in the same app worker. The in-memory cache holds at most 128 pairs and clears when the worker restarts.
