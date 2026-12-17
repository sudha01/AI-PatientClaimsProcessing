from pathlib import Path

from claims.indexer import chunk_text, extract_text, index_claim

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "synthetic-claim.pdf"


def test_sample_pdf_contains_dollar_amount() -> None:
    text = extract_text(SAMPLE.read_bytes())
    assert "Alex Rivera" in text
    assert "$42.00" in text
    assert "Patient Responsibility: $42.00" in chunk_text(text)


class FakeStore:
    def download_pdf(self, document_id: str) -> bytes:
        return SAMPLE.read_bytes()


class FakeCollection:
    def __init__(self) -> None:
        self.added: dict | None = None
        self.deleted: list[str] = []

    def get(self, where: dict) -> dict:
        return {"ids": ["old"]}

    def delete(self, ids: list[str]) -> None:
        self.deleted.extend(ids)

    def add(self, **kwargs) -> None:
        self.added = kwargs


def test_index_claim_stores_one_vector_per_line() -> None:
    collection = FakeCollection()

    def embed(texts: list[str]) -> list[list[float]]:
        return [[float(len(text)), 1.0] for text in texts]

    result = index_claim(FakeStore(), "doc-1", collection, embed=embed)
    assert result["chunks"] >= 7
    assert collection.deleted == ["old"]
    assert collection.added["ids"][0] == "doc-1:0"
    assert any("$42.00" in text for text in collection.added["documents"])
