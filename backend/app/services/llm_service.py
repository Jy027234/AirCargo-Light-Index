"""LLM analysis service — OpenAI-compatible API with parse governance pipeline.

Optimizations:
- Async LLM client with semaphore-based concurrency limit
- Smart text truncation before sending to LLM
- Batch DB commits instead of per-record commits
- Structured logging for LLM failures
"""
import asyncio
import json
import logging
import os
import time
from typing import Any

from openai import AsyncOpenAI, OpenAI, APIError, APITimeoutError
from sqlalchemy.orm import Session

from ..config import settings
from ..models import ParseJob, ParseResult

from ..llm_analyzer import analyze_text as mock_analyze_text

from .template_matcher import detect_template
from .schema_builder import build_extraction_schema, build_user_prompt
from .rule_validator import validate_batch
from .confidence_scorer import score_record, determine_review_needed, create_review_items
from .feedback_loop import build_few_shot_prompt

logger = logging.getLogger(__name__)

# Concurrency limit for LLM calls
_llm_semaphore = asyncio.Semaphore(2)

# Max text length to send to LLM (approx 4K tokens)
MAX_TEXT_CHARS = 10000


def _get_client() -> OpenAI | None:
    """Get synchronous OpenAI-compatible client."""
    dash_key = settings.dashscope_api_key or os.getenv("DASHSCOPE_API_KEY")
    if dash_key:
        return OpenAI(
            api_key=dash_key,
            base_url=settings.dashscope_base_url,
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )
    api_key = settings.openai_api_key or os.getenv("OPENAI_API_KEY")
    if api_key:
        return OpenAI(
            api_key=api_key,
            base_url=settings.openai_base_url,
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )
    return None


def _get_async_client() -> AsyncOpenAI | None:
    """Get async OpenAI-compatible client."""
    dash_key = settings.dashscope_api_key or os.getenv("DASHSCOPE_API_KEY")
    if dash_key:
        return AsyncOpenAI(
            api_key=dash_key,
            base_url=settings.dashscope_base_url,
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )
    api_key = settings.openai_api_key or os.getenv("OPENAI_API_KEY")
    if api_key:
        return AsyncOpenAI(
            api_key=api_key,
            base_url=settings.openai_base_url,
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )
    return None


def _resolve_model() -> str:
    dash_key = settings.dashscope_api_key or os.getenv("DASHSCOPE_API_KEY")
    return settings.dashscope_model if dash_key else settings.openai_model


def _truncate_text(text: str, max_chars: int = MAX_TEXT_CHARS) -> str:
    """Truncate text to fit LLM context window, preserving header lines."""
    if len(text) <= max_chars:
        return text
    # Keep first 20% and last 80% of allowed length to preserve headers and tail data
    head_len = max_chars // 5
    tail_len = max_chars - head_len - 100  # 100 chars for truncation marker
    return text[:head_len] + "\n\n...[中间内容已截断，共" + str(len(text)) + "字符]...\n\n" + text[-tail_len:]


async def _call_llm_with_retry(
    client: AsyncOpenAI,
    model: str,
    system_prompt: str,
    user_prompt: str,
) -> tuple[list[dict[str, Any]], int, int]:
    """Call LLM with semaphore limit and exponential backoff retry.

    Returns (records, latency_ms, tokens).
    """
    async with _llm_semaphore:
        for attempt in range(3):
            try:
                start = time.time()
                response = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.1,
                    response_format={"type": "json_object"},
                )
                latency = int((time.time() - start) * 1000)
                tokens = response.usage.total_tokens if response.usage else 0

                content = response.choices[0].message.content or "{}"
                parsed = json.loads(content)

                if isinstance(parsed, list):
                    records = parsed
                elif "records" in parsed:
                    records = parsed["records"]
                elif "facts" in parsed:
                    records = parsed["facts"]
                elif "data" in parsed:
                    records = parsed["data"]
                else:
                    records = [parsed]

                return records, latency, tokens

            except APITimeoutError as e:
                logger.warning(f"LLM timeout (attempt {attempt + 1}/3): {e}")
                if attempt < 2:
                    await asyncio.sleep(2 ** attempt)
                else:
                    raise
            except APIError as e:
                logger.error(f"LLM API error (attempt {attempt + 1}/3): {e}")
                if e.status_code == 429 and attempt < 2:
                    await asyncio.sleep(2 ** attempt)
                else:
                    raise

    return [], 0, 0


def analyze_with_governance(
    raw_text: str,
    source_type: str,
    db: Session,
    raw_input_id: int | None = None,
    filename: str | None = None,
) -> dict[str, Any]:
    """Full parse governance pipeline (sync wrapper for FastAPI).

    For async version, use analyze_with_governance_async().
    """
    # Run async version in event loop
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # We're in an async context — use run_coroutine_threadpool
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(
                    asyncio.run,
                    analyze_with_governance_async(raw_text, source_type, db, raw_input_id, filename)
                )
                return future.result()
        else:
            return loop.run_until_complete(
                analyze_with_governance_async(raw_text, source_type, db, raw_input_id, filename)
            )
    except RuntimeError:
        # No event loop — create one
        return asyncio.run(
            analyze_with_governance_async(raw_text, source_type, db, raw_input_id, filename)
        )


async def analyze_with_governance_async(
    raw_text: str,
    source_type: str,
    db: Session,
    raw_input_id: int | None = None,
    filename: str | None = None,
) -> dict[str, Any]:
    """Async full parse governance pipeline."""
    # Step 1: Template Detection
    template_info = detect_template(raw_text, filename, db)
    template_code = template_info["template_code"]

    # Step 2: Build Schema + Few-shot
    schema = build_extraction_schema(template_code, db)
    few_shot = build_few_shot_prompt(template_code, db)

    # Step 3: Truncate text for LLM
    truncated_text = _truncate_text(raw_text)

    # Step 4: LLM Extraction
    client = _get_async_client()
    records: list[dict[str, Any]] = []
    llm_model = _resolve_model()
    llm_tokens = 0
    llm_latency = 0

    if client:
        system_prompt = schema["system_prompt"]
        if few_shot:
            system_prompt += "\n\n" + few_shot

        user_prompt = build_user_prompt(truncated_text, schema)

        try:
            records, llm_latency, llm_tokens = await _call_llm_with_retry(
                client, llm_model, system_prompt, user_prompt
            )
        except (APITimeoutError, APIError, json.JSONDecodeError) as e:
            logger.warning(f"LLM call failed, falling back to mock: {type(e).__name__}: {e}")
            records = mock_analyze_text(raw_text, source_type)
            llm_model = "mock_fallback"
        except Exception as e:
            logger.error(f"Unexpected LLM error: {type(e).__name__}: {e}")
            records = mock_analyze_text(raw_text, source_type)
            llm_model = "mock_fallback"
    else:
        records = mock_analyze_text(raw_text, source_type)
        llm_model = "mock"

    # Normalize records
    records = _normalize_records(records)

    # Step 5: Rule Validation
    validation = validate_batch(records, template_code, db)

    # Step 6: Confidence Scoring
    scored_records = []
    for rec in records:
        scores = score_record(rec, raw_text, db)
        rec["_confidence"] = scores
        scored_records.append(rec)

    # Step 7: Create Parse Job (single commit)
    parse_job = ParseJob(
        raw_input_id=raw_input_id,
        detected_template=template_code,
        template_confidence=template_info["confidence"],
        status="validating" if validation["failed"] > 0 else "approved",
        llm_model_used=llm_model,
        llm_tokens_used=llm_tokens,
        llm_latency_ms=llm_latency,
        validation_errors=json.dumps(validation["errors"]),
        validation_passed=validation["failed"] == 0,
        needs_review=False,
    )
    db.add(parse_job)
    db.commit()
    db.refresh(parse_job)

    # Step 8: Batch create ParseResults (single commit)
    needs_review = False
    review_reasons = []
    review_items_to_create = []

    for rec in scored_records:
        scores = rec.pop("_confidence", {})
        overall = scores.get("overall", 0)
        field_scores = scores.get("fields", {})

        need_review, low_fields, reason = determine_review_needed(scores)
        if need_review:
            needs_review = True
            review_reasons.append(reason)

        pr = ParseResult(
            parse_job_id=parse_job.id,
            raw_input_id=raw_input_id,
            fact_type=rec.get("fact_type", "awb"),
            flight_no=rec.get("flight_no"),
            flight_date=rec.get("flight_date"),
            origin=rec.get("origin"),
            dest=rec.get("dest"),
            route=rec.get("route"),
            awb_no=rec.get("awb_no"),
            uld_id=rec.get("uld_id"),
            position=rec.get("position"),
            cargo_type=rec.get("cargo_type"),
            pieces=rec.get("pieces"),
            weight_kg=rec.get("weight_kg"),
            chargeable_weight=rec.get("chargeable_weight"),
            price_100kg=rec.get("price_100kg"),
            price_4t=rec.get("price_4t"),
            price_5t=rec.get("price_5t"),
            field_confidence=json.dumps(field_scores),
            overall_confidence=overall,
            status="pending_review" if need_review else "approved",
        )
        db.add(pr)

        if need_review and low_fields:
            review_items_to_create.append((pr, rec, scores, low_fields))

    db.commit()

    # Refresh all ParseResults to get their IDs
    for pr, rec, scores, low_fields in review_items_to_create:
        db.refresh(pr)
        create_review_items(parse_job.id, pr.id, rec, scores, low_fields, db)

    # Update parse job status
    if needs_review:
        parse_job.status = "reviewing"
        parse_job.needs_review = True
        parse_job.review_reason = "; ".join(review_reasons)
    elif validation["failed"] > 0:
        parse_job.status = "validating"
    else:
        parse_job.status = "approved"

    db.commit()

    return {
        "job_id": parse_job.id,
        "template": template_info,
        "records": scored_records,
        "validation": validation,
        "needs_review": needs_review,
        "review_reason": "; ".join(review_reasons) if review_reasons else None,
    }


def _normalize_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize LLM output to standard field names."""
    normalized = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        normalized.append({
            "fact_type": rec.get("fact_type") or "awb",
            "flight_no": rec.get("flight_no"),
            "flight_date": rec.get("flight_date"),
            "origin": rec.get("origin"),
            "dest": rec.get("dest"),
            "route": rec.get("route"),
            "awb_no": rec.get("awb_no"),
            "uld_id": rec.get("uld_id"),
            "position": rec.get("position"),
            "cargo_type": rec.get("cargo_type"),
            "pieces": rec.get("pieces"),
            "weight_kg": rec.get("weight_kg"),
            "chargeable_weight": rec.get("chargeable_weight"),
            "price_100kg": rec.get("price_100kg"),
            "price_4t": rec.get("price_4t"),
            "price_5t": rec.get("price_5t"),
            "metadata_json": json.dumps(rec.get("metadata", {})),
        })
    return normalized


# Backward-compatible function
def analyze_with_llm(raw_text: str, source_type: str = "mixed") -> list[dict[str, Any]]:
    """Legacy API — returns facts without governance tracking."""
    client = _get_client()
    if not client:
        return mock_analyze_text(raw_text, source_type)

    model = _resolve_model()
    truncated = _truncate_text(raw_text)

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You extract structured aviation cargo data. Always return valid JSON array."},
                {"role": "user", "content": _build_simple_prompt(truncated, source_type)},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        parsed = json.loads(content)
        records = parsed if isinstance(parsed, list) else parsed.get("records", parsed.get("facts", []))
        return _normalize_records(records)
    except Exception as e:
        logger.warning(f"Legacy LLM call failed: {e}, using mock fallback")
        return mock_analyze_text(raw_text, source_type)


def _build_simple_prompt(raw_text: str, source_type: str) -> str:
    return f"""Extract structured cargo facts from the text below.
Return a JSON object with a "records" array. Each record should have:
fact_type, flight_no, flight_date, origin, dest, route, awb_no, uld_id,
position, cargo_type, pieces, weight_kg, chargeable_weight, price_100kg, price_4t, price_5t.
Use null for unknown fields.

Source type: {source_type}

Text:
{raw_text}
"""
