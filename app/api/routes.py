import base64
import io
import time
from typing import Any

import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse

from app.models.schemas import (
    AssistRequest,
    AssistResponse,
    BatchRemarkRequest,
    BatchValidationResponse,
    CompletionSuggestion,
    ContextHint,
    HealthResponse,
    RemarkRequest,
    SpellError,
    ValidationResponse,
)

router = APIRouter(prefix="/api/v1", tags=["CRM Remark Validation"])

_COMMON_REMARK_NAMES = (
    "remark",
    "remarks",
    "sales_remark",
    "sales_remarks",
    "crm_remark",
    "crm_remarks",
    "comment",
    "comments",
    "note",
    "notes",
    "sales_note",
    "sales_notes",
    "customer_remark",
    "customer_feedback",
    "feedback",
    "description",
    "text",
)


def _detect_remark_column(columns: list[str]) -> str | None:
    # Exact or normalized match
    col_map = {str(col).strip().casefold(): str(col) for col in columns}
    for candidate in _COMMON_REMARK_NAMES:
        if candidate in col_map:
            return col_map[candidate]

    # Partial / substring match
    for col_clean, original in col_map.items():
        for candidate in ("remark", "comment", "note", "feedback", "desc"):
            if candidate in col_clean:
                return original

    # Default to first column if only one column exists
    if len(columns) == 1:
        return str(columns[0])

    return None


def _load_dataframe(file_bytes: bytes, filename: str) -> pd.DataFrame:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext in ("xlsx", "xls"):
        return pd.read_excel(io.BytesIO(file_bytes))
    elif ext == "csv" or not ext:
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding="utf-8-sig")
        except UnicodeDecodeError:
            return pd.read_csv(io.BytesIO(file_bytes), encoding="latin1")
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '.{ext}'. Please upload an Excel (.xlsx, .xls) or CSV (.csv) file.",
        )


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    classifier = request.app.state.classifier
    suggestion_service = request.app.state.suggestion_service
    model_status = classifier.status()

    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        model_ready=bool(model_status["ready"]),
        model_source=model_status.get("source"),
        model_message=str(model_status["message"]),
        gpt_suggestions_enabled=settings.enable_gpt_suggestions,
        gpt_configured=suggestion_service.configured,
    )


@router.get("/model/status")
async def model_status(request: Request) -> dict[str, object]:
    classifier = request.app.state.classifier
    return classifier.status()


@router.post("/validate", response_model=ValidationResponse)
async def validate_remark(payload: RemarkRequest, request: Request) -> ValidationResponse:
    service = request.app.state.validation_service
    return await service.validate(
        remark=payload.remark,
        generate_suggestions=payload.generate_suggestions,
        request_id=request.state.request_id,
    )


@router.post("/validate/batch", response_model=BatchValidationResponse)
async def validate_batch(payload: BatchRemarkRequest, request: Request) -> BatchValidationResponse:
    service = request.app.state.validation_service
    started = time.perf_counter()
    results: list[ValidationResponse] = []

    for index, remark in enumerate(payload.remarks, start=1):
        result = await service.validate(
            remark=remark,
            generate_suggestions=payload.generate_suggestions,
            request_id=f"{request.state.request_id}-{index}",
        )
        results.append(result)

    return BatchValidationResponse(
        results=results,
        count=len(results),
        processing_ms=round((time.perf_counter() - started) * 1000.0, 2),
    )


@router.post("/validate/file/inspect")
async def inspect_file(file: UploadFile = File(...)) -> dict[str, Any]:
    """Inspect uploaded Excel/CSV file to return column names and auto-detect the remark column."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file uploaded.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    try:
        df = _load_dataframe(content, file.filename)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    columns = [str(c) for c in df.columns]
    detected = _detect_remark_column(columns)

    return {
        "filename": file.filename,
        "columns": columns,
        "detected_column": detected,
        "row_count": len(df),
    }


@router.post("/validate/file")
async def validate_file(
    file: UploadFile = File(...),
    column_name: str | None = Form(None),
    generate_suggestions: bool = Form(False),
    output_format: str = Form("xlsx"),
    request: Request = None,
) -> dict[str, Any]:
    """Process a bulk Excel or CSV file with 1,000+ remarks and return statistics, preview, and base64 file data."""
    started = time.perf_counter()
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file uploaded.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    try:
        df = _load_dataframe(content, file.filename)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    if df.empty:
        raise HTTPException(status_code=400, detail="The uploaded file contains no rows of data.")

    columns = [str(c) for c in df.columns]
    target_column = column_name.strip() if column_name and column_name.strip() in columns else _detect_remark_column(columns)

    if not target_column or target_column not in df.columns:
        raise HTTPException(
            status_code=400,
            detail=f"Please specify a valid remark column. Available columns: {', '.join(columns)}",
        )

    remarks = [str(val) if pd.notna(val) else "" for val in df[target_column].tolist()]
    service = request.app.state.validation_service
    batch_results = await service.validate_bulk(remarks, generate_suggestions=True)

    # User specified exact labels: Valid, Invalid, Needs Improvement
    df["Validation Result"] = [r["display_label"] for r in batch_results]
    df["Confidence"] = [r["confidence"] for r in batch_results]
    df["Suggestion 1"] = [
        r["suggestions"][0] if len(r.get("suggestions", [])) > 0 else "" for r in batch_results
    ]
    df["Suggestion 2"] = [
        r["suggestions"][1] if len(r.get("suggestions", [])) > 1 else "" for r in batch_results
    ]

    valid_count = int((df["Validation Result"] == "Valid").sum())
    needs_count = int((df["Validation Result"] == "Needs Improvement").sum())
    invalid_count = int((df["Validation Result"] == "Invalid").sum())

    # Generate preview (first 10 rows)
    preview_df = df.head(10).fillna("")
    preview_rows = preview_df.to_dict(orient="records")

    # Generate downloadable file bytes
    out_fmt = "xlsx" if output_format.lower() in ("xlsx", "excel") else "csv"
    buf = io.BytesIO()

    stem = file.filename.rsplit(".", 1)[0]
    download_filename = f"{stem}_validated.{out_fmt}"

    if out_fmt == "xlsx":
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False)
    else:
        df.to_csv(buf, index=False, encoding="utf-8-sig")

    buf.seek(0)
    file_base64 = base64.b64encode(buf.read()).decode("ascii")
    elapsed_ms = (time.perf_counter() - started) * 1000.0

    return {
        "status": "success",
        "filename": file.filename,
        "target_column": target_column,
        "row_count": len(df),
        "valid_count": valid_count,
        "needs_improvement_count": needs_count,
        "invalid_count": invalid_count,
        "processing_ms": round(elapsed_ms, 2),
        "preview_rows": preview_rows,
        "preview_columns": list(df.columns),
        "file_base64": file_base64,
        "output_format": out_fmt,
        "download_filename": download_filename,
    }


# ── Typing Assist Endpoints ──────────────────────────────────────────────

@router.post("/assist", response_model=AssistResponse, summary="Real-time typing assist (combined)")
async def assist_combined(payload: AssistRequest, request: Request) -> AssistResponse:
    """Run all three assist layers (spell, hints, completions) in one call."""
    service = request.app.state.typing_assist_service
    raw = service.assist(payload.text)
    return AssistResponse(
        spell_errors=[SpellError(**e) for e in raw["spell_errors"]],
        context_hints=[ContextHint(**h) for h in raw["context_hints"]],
        completions=[CompletionSuggestion(**c) for c in raw["completions"]],
    )


@router.post("/assist/spell", summary="Spell check only")
async def assist_spell(payload: AssistRequest, request: Request) -> dict:
    """Returns spelling errors with character offsets and candidate corrections."""
    service = request.app.state.typing_assist_service
    errors = service.check_spelling(payload.text)
    return {"spell_errors": errors}


@router.post("/assist/hint", summary="Context hints only")
async def assist_hint(payload: AssistRequest, request: Request) -> dict:
    """Returns missing CRM remark elements (outcome, next-action, date)."""
    service = request.app.state.typing_assist_service
    hints = service.get_context_hints(payload.text)
    return {"context_hints": hints}


@router.post("/assist/complete", summary="Line completion suggestions only")
async def assist_complete(payload: AssistRequest, request: Request) -> dict:
    """Returns top-2 nearest CRM phrase completions using sentence-transformers."""
    service = request.app.state.typing_assist_service
    completions = service.get_completions(payload.text)
    return {"completions": completions}
