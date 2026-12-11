"""API integration tests for RedString FastAPI endpoints (`app.main`)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main as main_module
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(main_module, "ACTIVE_CASE_PATH", tmp_path / "active_case.rl")
    monkeypatch.setattr(main_module, "db", None)
    with TestClient(app) as test_client:
        yield test_client


def test_read_endpoints(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    graph = client.get("/api/graph")
    assert graph.status_code == 200
    graph_data = graph.json()
    assert graph_data["leaked_memo_ingested"] is False
    assert len(graph_data["nodes"]) > 0

    node = client.get("/api/node/person_marcus_vance")
    assert node.status_code == 200
    node_data = node.json()
    assert node_data["node"]["id"] == "person_marcus_vance"
    assert len(node_data["connections"]) > 0
    assert len(node_data["documents"]) > 0

    path = client.get("/api/path?source=person_marcus_vance&target=org_bluewater_holdings")
    assert path.status_code == 200
    assert path.json()["found"] is True

    flags = client.get("/api/red-flags")
    assert flags.status_code == 200
    assert len(flags.json()["contradictions"]) == 0


def test_demo_drop_ask_ingest_export_and_reset_flow(client: TestClient) -> None:
    drop = client.post("/api/demo/drop-leaked-memo")
    assert drop.status_code == 200
    assert drop.json()["doc_id"] == "doc_leaked_memo"

    flags = client.get("/api/red-flags")
    assert flags.status_code == 200
    assert len(flags.json()["contradictions"]) == 2

    ask = client.post(
        "/api/ask",
        json={"question": "How is Marcus Vance connected to Bluewater Holdings?"},
    )
    assert ask.status_code == 200
    ask_data = ask.json()
    assert len(ask_data["answer"]) > 0

    ingest = client.post(
        "/api/ingest/text",
        json={
            "title": "Harborview Dockside Audit Note",
            "date": "2026-03-27",
            "source_type": "Audit Note",
            "text": (
                "Inspector Elena Rostova reviewed Harborview Transit Authority invoices "
                "and flagged a payment from Apex Rail Systems to Meridian Advisory LLC."
            ),
        },
    )
    assert ingest.status_code == 200
    assert ingest.json()["doc_id"].startswith("doc_harborview_dockside_audit_note")

    export = client.get("/api/case/export")
    assert export.status_code == 200
    assert len(export.content) > 0

    reset = client.post("/api/demo/reset")
    assert reset.status_code == 200
    assert reset.json()["leaked_memo_ingested"] is False

    blank = client.post("/api/case/new")
    assert blank.status_code == 200
    blank_data = blank.json()
    assert blank_data["stats"]["total_nodes"] == 0
    assert blank_data["stats"]["total_edges"] == 0
    assert blank_data["is_demo_case"] is False
    assert blank_data["case_name"] == "Untitled Investigation"

    renamed = client.patch("/api/case/rename", json={"case_name": "Acme Vendor Audit"})
    assert renamed.status_code == 200
    assert renamed.json()["case_name"] == "Acme Vendor Audit"

    batch = client.post(
        "/api/ingest/files",
        files=[
            (
                "files",
                (
                    "memo_one.txt",
                    b"Sarah Lin leads Horizon Logistics LLC and signed a $2.5M contract with Vertex Supply Corp on January 10, 2026.",
                    "text/plain",
                ),
            ),
            (
                "files",
                (
                    "memo_two.txt",
                    b"On January 15, 2026, Vertex Supply Corp wired $400,000 to Pacific Holdings Ltd, which Sarah Lin secretly controls.",
                    "text/plain",
                ),
            ),
        ],
    )
    assert batch.status_code == 200
    batch_data = batch.json()
    assert batch_data["files_processed"] == 2
    assert batch_data["total_added_entities"] >= 3
    assert batch_data["total_added_relationships"] >= 2

    custom_graph = client.get("/api/graph").json()
    assert custom_graph["is_demo_case"] is False
    assert custom_graph["stats"]["total_nodes"] >= 5

    restored = client.post("/api/demo/reset")
    assert restored.status_code == 200
    assert restored.json()["is_demo_case"] is True
    assert restored.json()["stats"]["total_nodes"] == 22
