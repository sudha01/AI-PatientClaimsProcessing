"""LangGraph pipeline: download -> extract_text -> llm_extract -> retrieve_rules -> validate -> save."""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, TypedDict

from langgraph.graph import END, StateGraph
from pydantic import ValidationError

from claims.interfaces import ClaimRepo, LLMClient, VectorStore
from claims.eventlog import log_event
from claims.ocr import read_pdf_pages
from claims.schemas import ExtractedClaim, Finding
from claims.validation import status_for, validate_claim

SYSTEM_PROMPT = (
    "You extract fields from a patient claim document. Reply with ONE JSON object only, with exactly these keys: "
    "patient_name (string), patient_dob (string, as written), codes (array of NDC or CPT code strings), "
    "gross_charges, insurance_paid, discount, patient_responsibility (numbers in USD, no currency symbols), "
    "confidence (number 0..1 for how sure you are). Use null for anything not present. Do not invent values."
)
MAX_CHUNK_CHARS = 8000
MONEY_FIELDS = ("gross_charges", "insurance_paid", "discount", "patient_responsibility")


class ClaimState(TypedDict, total=False):
    document_id: str
    pdf: bytes
    pages: list[dict[str, Any]]
    text_source: str
    claim: dict[str, Any] | None
    rules: list[dict[str, Any]]
    findings: list[dict[str, Any]]
    status: str
    error: str


def chunk_pages(pages: list[dict[str, Any]], limit: int = MAX_CHUNK_CHARS) -> list[str]:
    """Group consecutive pages (with page markers) into chunks of at most `limit` characters."""
    chunks: list[str] = []
    current = ""
    for page in pages:
        if not page["text"].strip():
            continue
        block = f"--- Page {page['page']} ---\n{page['text'].strip()}"[:limit]
        if current and len(current) + len(block) + 1 > limit:
            chunks.append(current)
            current = ""
        current = f"{current}\n{block}" if current else block
    if current:
        chunks.append(current)
    return chunks


def merge_claims(claims: list[ExtractedClaim]) -> ExtractedClaim:
    """Combine per-chunk extractions of one claim.

    Identity fields: first value found. Codes: union in order. Amounts: last value found (totals/summary
    normally sit at the end). Confidence: lowest among chunks that found any data.
    """
    merged: dict[str, Any] = {"codes": []}
    for claim in claims:
        for name in ("patient_name", "patient_dob"):
            if merged.get(name) is None and getattr(claim, name):
                merged[name] = getattr(claim, name)
        for code in claim.codes:
            if code not in merged["codes"]:
                merged["codes"].append(code)
        for name in MONEY_FIELDS:
            if getattr(claim, name) is not None:
                merged[name] = getattr(claim, name)
    informative = [
        c.confidence for c in claims
        if c.patient_name or c.patient_dob or c.codes or any(getattr(c, n) is not None for n in MONEY_FIELDS)
    ]
    merged["confidence"] = min(informative) if informative else min(c.confidence for c in claims)
    return ExtractedClaim.model_validate(merged)


def parse_extraction(raw: str) -> ExtractedClaim:
    """Strictly parse model output; raises ValueError (incl. pydantic errors) when invalid."""
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("LLM output is not a JSON object")
    return ExtractedClaim.model_validate(data)


def _describe(step: str, state: ClaimState, result: ClaimState) -> str:
    merged: dict[str, Any] = {**state, **result}
    if step == "download":
        return f"Downloaded PDF from blob storage ({len(merged.get('pdf', b''))} bytes)"
    if step == "extract_text":
        return f"Read {len(merged.get('pages', []))} page(s) using {merged.get('text_source')}"
    if step == "llm_extract":
        if merged.get("claim") is None:
            return "No structured data extracted: " + "; ".join(f["message"] for f in merged.get("findings", []))
        confidence = merged["claim"].get("confidence")
        return f"LLM extracted structured fields (confidence {confidence})"
    if step == "retrieve_rules":
        return f"Retrieved {len(merged.get('rules', []))} policy rule(s) from the vector store"
    if step == "validate":
        errors = [f for f in merged.get("findings", []) if f["severity"] == "error"]
        warnings = [f for f in merged.get("findings", []) if f["severity"] == "warning"]
        return f"Validation finished: {len(errors)} error(s), {len(warnings)} warning(s)" + "".join(f"; {f['code']}" for f in errors)
    if step == "save":
        return f"Saved result; status is {merged.get('status')}"
    if step == "index":
        return "Indexed document text for search" if merged.get("status") == "SUCCEEDED" else "Indexing skipped"
    return "Step completed"


def build_graph(
    repo: ClaimRepo,
    llm: LLMClient,
    policies: VectorStore,
    indexer: Callable[[str, str], Any] | None = None,
) -> Any:
    def guarded(fn: Callable[[ClaimState], ClaimState]) -> Callable[[ClaimState], ClaimState]:
        def run(state: ClaimState) -> ClaimState:
            document_id = state["document_id"]
            try:
                result = fn(state)
            except Exception as exc:  # noqa: BLE001 - worker decides retry vs FAILED
                message = f"{fn.__name__}: {type(exc).__name__}: {exc}"
                log_event(repo, document_id, fn.__name__, f"Step failed: {exc}", "error")
                return {"error": message}
            log_event(repo, document_id, fn.__name__, _describe(fn.__name__, state, result))
            return result

        run.__name__ = fn.__name__
        return run

    def download(state: ClaimState) -> ClaimState:
        return {"pdf": repo.download_pdf(state["document_id"])}

    def extract_text(state: ClaimState) -> ClaimState:
        pages = read_pdf_pages(state["pdf"])
        sources = {p["source"] for p in pages}
        source = sources.pop() if len(sources) == 1 else "mixed"
        return {"pages": pages, "text_source": source if pages else "none"}

    def llm_extract(state: ClaimState) -> ClaimState:
        pages = state.get("pages", [])
        if not any(p["text"].strip() for p in pages):
            return {"claim": None, "findings": [_err("NO_TEXT", "The PDF has no readable text.")]}
        claims: list[ExtractedClaim] = []
        for chunk in chunk_pages(pages):
            try:
                claims.append(parse_extraction(llm.generate_json(SYSTEM_PROMPT, chunk)))
            except ValueError as exc:
                return {"claim": None, "findings": [_err("INVALID_LLM_OUTPUT", f"Model output failed schema validation: {exc}")]}
        return {"claim": merge_claims(claims).model_dump(mode="json"), "findings": []}

    def retrieve_rules(state: ClaimState) -> ClaimState:
        if state.get("claim") is None:
            return {"rules": []}
        claim = ExtractedClaim.model_validate(state["claim"])
        query = (
            "claim policy for codes "
            + ", ".join(claim.codes)
            + f" gross charges {claim.gross_charges} insurance paid {claim.insurance_paid} "
            f"discount {claim.discount} patient responsibility {claim.patient_responsibility}"
        )
        return {"rules": policies.query(query, limit=4)}

    def validate(state: ClaimState) -> ClaimState:
        findings = list(state.get("findings", []))
        if state.get("claim") is not None:
            claim = ExtractedClaim.model_validate(state["claim"])
            findings += [f.model_dump() for f in validate_claim(claim, state.get("rules", []))]
        return {"findings": findings}

    def save(state: ClaimState) -> ClaimState:
        findings = [Finding.model_validate(f) for f in state["findings"]]
        status = status_for(findings)
        reasons = [f.message for f in findings if f.severity == "error"]
        repo.update_status(
            state["document_id"],
            status,
            result_json=json.dumps(state.get("claim")),
            findings_json=json.dumps(state["findings"]),
            reasons_json=json.dumps(reasons),
            error="",
            page_count=len(state.get("pages", [])),
            text_source=state.get("text_source", ""),
        )
        return {"status": status}

    def index(state: ClaimState) -> ClaimState:
        # Best effort: indexing problems never change the claim's processing status.
        if indexer is not None and state.get("status") == "SUCCEEDED":
            text = "\n".join(p["text"] for p in state.get("pages", []))
            try:
                indexer(state["document_id"], text)
            except Exception as exc:  # noqa: BLE001
                logging.getLogger(__name__).warning("Indexing %s failed: %s", state["document_id"], exc)
        return {}

    def next_or_end(target: str) -> Callable[[ClaimState], str]:
        return lambda state: END if state.get("error") else target

    graph = StateGraph(ClaimState)
    steps = [download, extract_text, llm_extract, retrieve_rules, validate, save, index]
    for step in steps:
        graph.add_node(step.__name__, guarded(step))
    graph.set_entry_point("download")
    for current, following in zip(steps, steps[1:]):
        graph.add_conditional_edges(current.__name__, next_or_end(following.__name__))
    graph.add_edge("index", END)
    return graph.compile()


def _err(code: str, message: str) -> dict[str, Any]:
    return Finding(severity="error", code=code, message=message).model_dump()
