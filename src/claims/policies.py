"""Synthetic sample policy rules and a seeding entry point.

Run `python -m claims.seed_policies` once; it is idempotent.
"""

from __future__ import annotations

from claims.interfaces import LLMClient, VectorStore

POLICY_RULES: list[dict[str, str]] = [
    {"id": "POL-001", "title": "Required patient identity",
     "text": "Every claim must include the patient name and date of birth. Claims missing either field must be held for manual review."},
    {"id": "POL-002", "title": "Required procedure or drug codes",
     "text": "Every claim must list at least one NDC drug code or CPT procedure code. Claims without codes cannot be adjudicated automatically."},
    {"id": "POL-003", "title": "Patient responsibility arithmetic",
     "text": "Patient responsibility must equal gross charges minus insurance paid minus any manufacturer discount. Any mismatch greater than one cent requires manual review."},
    {"id": "POL-004", "title": "Copay assistance discount",
     "text": "A ConnectiveRx copay assistance discount may not exceed the amount remaining after insurance payment, and the patient responsibility may not be negative."},
    {"id": "POL-005", "title": "Insurance paid limit",
     "text": "Insurance paid must not exceed gross charges. If it does, the claim is flagged as a possible overpayment and requires manual review."},
    {"id": "POL-006", "title": "High value claims",
     "text": "Claims with gross charges above 10000 USD require a second reviewer before approval."},
    {"id": "POL-007", "title": "Extraction confidence",
     "text": "If the automated extraction confidence is below 0.7, the claim must be routed to manual review regardless of other checks."},
]


def seed_policies(store: VectorStore) -> int:
    store.add(
        ids=[rule["id"] for rule in POLICY_RULES],
        documents=[f"{rule['title']}: {rule['text']}" for rule in POLICY_RULES],
        metadatas=[{"title": rule["title"]} for rule in POLICY_RULES],
    )
    return len(POLICY_RULES)


def seed_default(embedder: LLMClient | None = None) -> int:
    from claims.llm import get_llm_client
    from claims.vectorstore import get_policy_store

    llm = embedder or get_llm_client()
    return seed_policies(get_policy_store(llm))
