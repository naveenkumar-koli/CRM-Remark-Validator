# Architecture

## POC scope

The current POC deliberately uses only `Remark` as the business input. `StageName` is not included yet. The goal is to validate whether a salesperson's CRM remark is meaningful and usable enough to support downstream analytics such as sentiment analysis.

## Runtime pipeline

```text
Salesperson remark
      |
      v
Input validation / normalization
      |
      v
High-confidence Rule Engine
      |
      +---- obvious failure ----> INVALID
      |
      v
Zero-shot DeBERTa-v3-xsmall
      |
      +---- VALID
      +---- NEEDS_IMPROVEMENT
      +---- INVALID
      |
      v
Deterministic reason code
      |
      v
GPT-4o suggestion service
      |
      +---- Suggestion 1
      +---- Suggestion 2
      |
      v
FastAPI response -> HTML/CSS/JS UI
```

## Component responsibilities

### Rule Engine
Only deterministic, high-confidence failures belong here: blank text, symbols-only content, numeric-only content, exact placeholder phrases, exact administrative phrases, obvious keyboard gibberish, and repeated-token noise. It intentionally avoids broad semantic rules.

### Zero-shot classifier
The POC model is `MoritzLaurer/deberta-v3-xsmall-zeroshot-v1.1-all-33`. It is an NLI-based zero-shot classifier built on DeBERTa-v3-xsmall. The application supplies descriptive natural-language candidate classes and maps the returned scores to the three business labels.

This is a POC classifier. Its raw score is not treated as a calibrated production probability.

### Suggestion service
GPT-4o generates exactly two concise alternative CRM sentences using Structured Outputs. The prompt forbids invention of customer names, dates, prices, requirements, outcomes, commitments, products, or next steps. Missing information must be represented with square-bracket placeholders.

If GPT is disabled, unconfigured, or unavailable, the system returns safe local fallback suggestions instead of failing the whole validation request.

### FastAPI
FastAPI owns request validation, routing, health/model status endpoints, error handling, request IDs, CORS, static UI delivery, and OpenAPI documentation.

### Browser UI
The UI supports:

- single-remark validation;
- model and GPT status indicators;
- example remarks;
- classification and POC confidence display;
- semantic score breakdown;
- rule-engine trace;
- two suggestion cards with Copy and Use actions;
- local browser history;
- keyboard shortcut (`Ctrl+Enter`);
- dark/light theme;
- responsive layout.

## Future production transition

When labelled CRM data is available, replace only the classifier implementation:

```text
ZeroShotRemarkClassifier
          |
          v
FineTunedDeBERTaClassifier
```

Keep the API contract and UI stable. Train and compare at least DeBERTa-v3-xsmall and DeBERTa-v3-small on the same grouped holdout set. Once StageName is introduced, the semantic input becomes `StageName + Remark` (and optionally a stage definition), while the rest of the pipeline remains unchanged.
