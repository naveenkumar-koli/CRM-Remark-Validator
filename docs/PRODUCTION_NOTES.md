# Production notes and controls

This repository is a production-structured POC, not a claim that the zero-shot model is already production-approved.

## Before production approval

1. Build a human-reviewed CRM gold dataset using consistent definitions for `VALID`, `NEEDS_IMPROVEMENT`, and `INVALID`.
2. Measure Macro F1, INVALID recall, VALID precision, confusion matrix, and business-risk errors.
3. Add stage-wise metrics when StageName is introduced.
4. Fine-tune DeBERTa-v3-xsmall and DeBERTa-v3-small using the same grouped train/validation/test split.
5. Calibrate model probabilities or set decision thresholds from a validation set. Do not reuse the zero-shot POC score as a production probability.
6. Review false accepts and false rejects with sales/CRM stakeholders.
7. Load-test P50/P95 latency, RAM, and throughput on deployment hardware.
8. Decide how CRM Save/Warning/Block behavior should work for each class and confidence band.

## Data protection

- Remark text is not written to application logs by default (`LOG_REMARK_TEXT=false`).
- Browser history is stored in localStorage on the user's own browser and can be cleared from the UI.
- When GPT suggestions are enabled, the remark is sent to the configured OpenAI API. Apply your organization's data-handling, retention, and access policies before production rollout.
- Disable GPT suggestions with `ENABLE_GPT_SUGGESTIONS=false` when external processing is not permitted.

## Prompt-injection resistance

The GPT suggestion system treats the remark as untrusted data and explicitly instructs the model to ignore instructions inside it. Structured Outputs restrict the expected response shape. Application-side validation still remains necessary.

## Deployment process model

Use one Uvicorn worker per model process initially. Each additional worker loads another copy of the Transformer model into memory. For higher throughput, benchmark horizontal instances and a load balancer rather than blindly increasing worker count.

## Availability

The classifier is lazily loaded on the first semantic request. Health checks do not force model loading. For environments that need warm readiness, add a deployment warm-up step that calls a known semantic validation after process start.

## Future StageName change

Stage must become explicit context once business rules require stage-specific validity. Do not train a remark-only classifier and later assume it understands stage appropriateness. The future classifier input should include StageName and, if useful, a short stage definition or expected evidence description.
