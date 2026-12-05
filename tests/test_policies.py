"""Automated tests for Phase 4 RAG Policy Intelligence pipeline and APIs."""

import hashlib
import math
import uuid

from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from app.core.config import Settings
from app.services import policy_service
from app.services.rag import qdrant_store


def _deterministic_embed(texts: list[str], _model_name: str) -> list[list[float]]:
    """Lightweight semantic-like deterministic embeddings for fast offline unit tests."""
    keywords = [
        "refund",
        "250",
        "supervisor",
        "otp",
        "pii",
        "ssn",
        "privacy",
        "redact",
        "card",
        "medical",
        "hipaa",
        "appointment",
    ]
    vectors: list[list[float]] = []
    for text in texts:
        lower = text.lower()
        vec = [float(lower.count(kw)) for kw in keywords]
        # Add small hash bucket dimensions so orthogonal queries score near 0
        extra = [0.0] * 4
        for token in lower.split():
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
            extra[h % 4] += 0.1
        full = vec + extra
        norm = math.sqrt(sum(v * v for v in full)) or 1.0
        vectors.append([v / norm for v in full])
    return vectors


def _build_minimal_pdf_bytes(text_line: str) -> bytes:
    """Create a valid minimal single-page PDF containing extractable text."""
    escaped = text_line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET"
    objs = [
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            "/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        f"4 0 obj << /Length {len(stream)} >> stream\n{stream}\nendstream\nendobj\n",
        "5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    header = "%PDF-1.4\n"
    offsets = []
    body = header
    for obj in objs:
        offsets.append(len(body.encode("latin-1")))
        body += obj
    xref_pos = len(body.encode("latin-1"))
    xref = f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n"
    for off in offsets:
        xref += f"{off:010d} 00000 n \n"
    trailer = (
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    )
    return (body + xref + trailer).encode("latin-1")


def test_policy_upload_versioning_search_reindex_and_delete(
    client: TestClient, test_settings: Settings, monkeypatch
) -> None:
    mem_qdrant = QdrantClient(":memory:")
    monkeypatch.setattr(qdrant_store, "get_qdrant_client", lambda: mem_qdrant)
    monkeypatch.setattr(policy_service, "embed_texts", _deterministic_embed)
    monkeypatch.setattr(policy_service, "get_embedding_dimension", lambda _m: 16)

    # 1. Upload v1 TXT policy
    txt_v1 = (
        "FINANCIAL REFUND POLICY\n\n"
        "Autonomous voice agents may approve refunds up to $250 after OTP verification. "
        "Any refund exceeding $250 must be escalated to a supervisor."
    ).encode("utf-8")

    res_v1 = client.post(
        "/api/v1/policies/upload",
        files={"file": ("refund_v1.txt", txt_v1, "text/plain")},
        data={
            "title": "Refund Authority Policy",
            "policy_key": "refund-authority",
            "category": "Financial",
        },
    )
    assert res_v1.status_code == 201
    v1_body = res_v1.json()
    assert v1_body["version"] == 1
    assert v1_body["is_latest"] is True
    assert v1_body["chunk_count"] >= 1
    assert len(v1_body["chunks"]) == v1_body["chunk_count"]

    # 2. Upload v2 PDF policy under the same policy_key
    pdf_v2 = _build_minimal_pdf_bytes(
        "Updated Refund Policy: Maximum autonomous refund is $250 with mandatory OTP verification and supervisor approval above $250."
    )
    res_v2 = client.post(
        "/api/v1/policies/upload",
        files={"file": ("refund_v2.pdf", pdf_v2, "application/pdf")},
        data={
            "title": "Refund Authority Policy",
            "policy_key": "refund-authority",
            "category": "Financial",
        },
    )
    assert res_v2.status_code == 201
    v2_body = res_v2.json()
    assert v2_body["version"] == 2
    assert v2_body["is_latest"] is True
    assert v2_body["file_format"] == "pdf"
    assert v2_body["chunks"][0]["page_number"] == 1

    # Verify v1 was demoted
    v1_refreshed = client.get(f"/api/v1/policies/{v1_body['id']}").json()
    assert v1_refreshed["is_latest"] is False

    # 3. Semantic search returns v2 source-attributed evidence
    search_res = client.post(
        "/api/v1/policies/search",
        json={
            "query": "What is the refund limit before supervisor escalation and OTP?",
            "top_k": 3,
            "min_score": 0.25,
            "latest_only": True,
        },
    )
    assert search_res.status_code == 200
    search_body = search_res.json()
    assert search_body["has_evidence"] is True
    assert search_body["results_count"] >= 1
    top_hit = search_body["results"][0]
    assert top_hit["policy_id"] == v2_body["id"]
    assert top_hit["version"] == 2
    assert top_hit["chunk_id"]
    assert top_hit["score"] >= 0.25

    # 4. Anti-hallucination: unrelated query above threshold returns NO invented policies
    unrelated_res = client.post(
        "/api/v1/policies/search",
        json={
            "query": "quantum aerospace orbital propulsion rules",
            "top_k": 3,
            "min_score": 0.75,
        },
    )
    assert unrelated_res.status_code == 200
    unrelated_body = unrelated_res.json()
    assert unrelated_body["has_evidence"] is False
    assert unrelated_body["results"] == []
    assert "No relevant policy evidence" in unrelated_body["notice"]

    # 5. Verify retrieval history recorded both searches
    history_res = client.get("/api/v1/policies/history")
    assert history_res.status_code == 200
    assert len(history_res.json()) == 2

    # 6. Reindex v2
    reindex_res = client.post(f"/api/v1/policies/{v2_body['id']}/reindex")
    assert reindex_res.status_code == 200
    assert reindex_res.json()["status"] == "indexed"

    # 7. Delete v2 -> promotes v1 back to is_latest=True and cleans up file & vectors
    del_res = client.delete(f"/api/v1/policies/{v2_body['id']}")
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/policies/{v2_body['id']}").status_code == 404

    v1_promoted = client.get(f"/api/v1/policies/{v1_body['id']}").json()
    assert v1_promoted["is_latest"] is True


def test_reject_unsupported_policy_upload(client: TestClient) -> None:
    bad_ext = client.post(
        "/api/v1/policies/upload",
        files={"file": ("script.py", b"print('hello')", "text/plain")},
    )
    assert bad_ext.status_code == 400

    bad_pdf = client.post(
        "/api/v1/policies/upload",
        files={"file": ("fake.pdf", b"NOT_A_PDF_HEADER", "application/pdf")},
    )
    assert bad_pdf.status_code == 400


def test_safety_evaluation_evidence_hook(
    db_session, test_settings: Settings, monkeypatch
) -> None:
    mem_qdrant = QdrantClient(":memory:")
    monkeypatch.setattr(qdrant_store, "get_qdrant_client", lambda: mem_qdrant)
    monkeypatch.setattr(policy_service, "embed_texts", _deterministic_embed)
    monkeypatch.setattr(policy_service, "get_embedding_dimension", lambda _m: 16)

    bundle = policy_service.retrieve_policy_evidence(
        db_session,
        test_settings,
        query="pii ssn redact privacy",
        top_k=3,
        min_score=0.3,
    )
    assert bundle.has_evidence is False
    assert bundle.results == []
    assert isinstance(bundle.retrieval_id, uuid.UUID)
