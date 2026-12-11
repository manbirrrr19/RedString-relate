"""Unit tests for RedString Relate database layer (`app.db` & `app.seed`)."""

from __future__ import annotations

from pathlib import Path

import relate

from app.seed import LEAKED_MEMO_DOCUMENT, seed_database


def test_seed_database_creates_non_empty_rl_with_expected_labels(tmp_path: Path) -> None:
    db_path = tmp_path / "test_case.rl"
    db = seed_database(db_path, include_leaked_memo=False)
    try:
        assert db_path.exists()
        assert db_path.stat().st_size > 0
        assert not db.is_empty()

        graph = db.get_full_graph()
        labels = {node.label for node in graph.nodes}
        assert {"Document", "Person", "Organization", "Event", "Claim"}.issubset(labels)
        assert sum(1 for n in graph.nodes if n.label == "Document") == 5
    finally:
        db.close()


def test_get_full_graph_leaked_memo_flag(tmp_path: Path) -> None:
    db_path = tmp_path / "test_memo_flag.rl"
    db = seed_database(db_path, include_leaked_memo=False)
    try:
        before = db.get_full_graph()
        assert before.leaked_memo_ingested is False

        doc = LEAKED_MEMO_DOCUMENT
        db.upsert_document_extraction(
            doc_id=doc["doc_id"],
            title=doc["title"],
            date=doc["date"],
            source_type=doc["source_type"],
            text=doc["text"],
            extraction=doc["extraction"],
            mode="demo_fixture",
        )

        after = db.get_full_graph()
        assert after.leaked_memo_ingested is True
        assert sum(1 for n in after.nodes if n.label == "Document") == 6
    finally:
        db.close()


def test_detect_red_flags_contradictions_before_and_after_leaked_memo(tmp_path: Path) -> None:
    db_path = tmp_path / "test_red_flags.rl"
    db = seed_database(db_path, include_leaked_memo=False)
    try:
        before = db.detect_red_flags()
        assert len(before.contradictions) == 0

        doc = LEAKED_MEMO_DOCUMENT
        db.upsert_document_extraction(
            doc_id=doc["doc_id"],
            title=doc["title"],
            date=doc["date"],
            source_type=doc["source_type"],
            text=doc["text"],
            extraction=doc["extraction"],
            mode="demo_fixture",
        )

        after = db.detect_red_flags()
        assert len(after.contradictions) == 2
    finally:
        db.close()


def test_find_hidden_link_transitions_to_financial_trail(tmp_path: Path) -> None:
    db_path = tmp_path / "test_hidden_link.rl"
    db = seed_database(db_path, include_leaked_memo=False)
    try:
        before = db.find_hidden_link("person_marcus_vance", "org_bluewater_holdings")
        assert before.found is True
        before_names = {s.source_name for s in before.steps} | {s.target_name for s in before.steps}
        assert "Meridian Advisory LLC" not in before_names

        doc = LEAKED_MEMO_DOCUMENT
        db.upsert_document_extraction(
            doc_id=doc["doc_id"],
            title=doc["title"],
            date=doc["date"],
            source_type=doc["source_type"],
            text=doc["text"],
            extraction=doc["extraction"],
            mode="demo_fixture",
        )

        after = db.find_hidden_link("person_marcus_vance", "org_bluewater_holdings")
        assert after.found is True
        after_names = {s.source_name for s in after.steps} | {s.target_name for s in after.steps}
        assert "Vance Family Trust" in after_names
        assert "Meridian Advisory LLC" in after_names
        assert "Bluewater Holdings Ltd." in after_names
    finally:
        db.close()


def test_get_entity_evidence_returns_connections_and_documents(tmp_path: Path) -> None:
    db_path = tmp_path / "test_evidence.rl"
    db = seed_database(db_path, include_leaked_memo=False)
    try:
        evidence = db.get_entity_evidence("person_marcus_vance")
        assert evidence is not None
        assert evidence.node.id == "person_marcus_vance"
        assert len(evidence.connections) > 0
        assert len(evidence.documents) > 0
    finally:
        db.close()


def test_export_snapshot_creates_readable_rl_file(tmp_path: Path) -> None:
    db_path = tmp_path / "test_source.rl"
    export_path = tmp_path / "exported.rl"
    db = seed_database(db_path, include_leaked_memo=False)
    try:
        out = db.export_snapshot(export_path)
        assert out == export_path
        assert export_path.exists()
        assert export_path.stat().st_size > 0

        conn = relate.connect(str(export_path))
        try:
            rows = conn.execute("MATCH (n) RETURN count(n) AS cnt").data()
            assert int(rows[0]["cnt"]) > 0
        finally:
            conn.close()
    finally:
        db.close(shutdown_executor=True)


def test_multithreaded_queries_respect_thread_affinity(tmp_path: Path) -> None:
    """Verify concurrent calls from FastAPI-like worker threads never trigger Relate thread-affinity errors."""
    from concurrent.futures import ThreadPoolExecutor

    db_path = tmp_path / "test_threaded.rl"
    db = seed_database(db_path, include_leaked_memo=False)
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            f_graph = pool.submit(db.get_full_graph)
            f_flags = pool.submit(db.detect_red_flags)
            f_path = pool.submit(db.find_hidden_link, "person_marcus_vance", "org_bluewater_holdings")
            doc = LEAKED_MEMO_DOCUMENT
            f_ingest = pool.submit(
                db.upsert_document_extraction,
                doc["doc_id"],
                doc["title"],
                doc["date"],
                doc["source_type"],
                doc["text"],
                doc["extraction"],
                "demo_fixture",
            )
            assert f_graph.result().stats.total_nodes >= 22
            assert f_flags.result().total_flags >= 1
            assert f_path.result().found is True
            assert f_ingest.result().added_contradictions == 2
    finally:
        db.close(shutdown_executor=True)
