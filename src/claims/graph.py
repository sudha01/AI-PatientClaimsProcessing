"""LangGraph pipeline: download -> extract_text -> llm_extract -> retrieve_rules -> validate -> save."""

from __future__ import annotations

import json
from typing import Any, Callable, TypedDict

from langgraph.graph import END, StateGraph
from pydantic import ValidationError

from claims.interfaces import ClaimRepo, LLMClient, VectorStore
from claims.ocr import read_pdf_text
from claims.schemas import ExtractedClaim, Finding
from claims.validation import status_for, validate_claim

SYSTEM_PROMPT = (
    "You extract fields from a patient claim document. Reply with ONE JSON object only, with exactly these keys: "
    "patient_name (string), patient_dob (string, as written), codes (array of NDC or CPT code strings), "
    "gross_charges, insurance_paid, discount, patient_responsibility (numbers in USD, no currency symbols), "
    "confidence (number 0..1 for how sure you are). Use null for anything not present. Do not invent values."
)
MAX_TEXT_CHARS = 12000


class ClaimState(TypedDict, total=False):
    document_id: str
    pdf: bytes
    text: str
    text_source: str
    claim: dict[str, Any] | None
    rules: list[dict[str, Any]]
    findings: list[dict[str, Any]]
    status: str
    error: str


def parse_extraction(raw: str) -> ExtractedClaim:
    """Strictly parse model output; raises ValueError (incl. pydantic errors) when invalid."""
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("LLM output is not a JSON object")
    return ExtractedClaim.model_validate(data)


def build_graph(repo: ClaimRepo, llm: LLMClient, policies: VectorStore) -> Any:
    def guarded(fn: Callable[[ClaimState], ClaimState]) -> Callable[[ClaimState], ClaimState]:
        def run(state: ClaimState) -> ClaimState:
            try:
                return fn(state)
            except Exception as exc:  # noqa: BLE001 - worker decides retry vs FAILED
                return {"error": f"{fn.__name__}: {type(exc).__name__}: {exc}"}

        run.__name__ = fn.__name__
        return run

    def download(state: ClaimState) -> ClaimState:
        return {"pdf": repo.download_pdf(state["document_id"])}

    def extract_text(state: ClaimState) -> ClaimState:
        text, source = read_pdf_text(state["pdf"])
        return {"text": text, "text_source": source}

    def llm_extract(state: ClaimState) -> ClaimState:
        text = state["text"].strip()
        if not text:
            return {"claim": None, "findings": [_err("NO_TEXT", "The PDF has no readable text.")]}
        raw = llm.generate_json(SYSTEM_PROMPT, text[:MAX_TEXT_CHARS])
        try:
            claim = parse_extraction(raw)
        except ValueError as exc:
            return {"claim": None, "findings": [_err("INVALID_LLM_OUTPUT", f"Model output failed schema validation: {exc}")]}
        return {"claim": claim.model_dump(mode="json"), "findings": []}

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
        )
        return {"status": status}

    def next_or_end(target: str) -> Callable[[ClaimState], str]:
        return lambda state: END if state.get("error") else target

    graph = StateGraph(ClaimState)
    steps = [download, extract_text, llm_extract, retrieve_rules, validate, save]
    for step in steps:
        graph.add_node(step.__name__, guarded(step))
    graph.set_entry_point("download")
    for current, following in zip(steps, steps[1:]):
        graph.add_conditional_edges(current.__name__, next_or_end(following.__name__))
    graph.add_edge("save", END)
    return graph.compile()


def _err(code: str, message: str) -> dict[str, Any]:
    return Finding(severity="error", code=code, message=message).model_dump()
