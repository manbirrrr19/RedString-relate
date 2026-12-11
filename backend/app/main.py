"""FastAPI server for RedString — Investigative Graph Corkboard powered by Relate by Neo4j."""

from __future__ import annotations

import io
import os
import shutil
import tempfile
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
import re

import relate
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pypdf import PdfReader

from .db import RedStringDB, slugify_id
from .extractor import extract_document, get_gemini_model, is_gemini_configured
from .models import (
    AskRequest,
    AskResponse,
    BatchIngestResponse,
    GraphResponse,
    HealthResponse,
    IngestResponse,
    IngestTextRequest,
    NodeEvidenceResponse,
    PathResponse,
    RedFlagsResponse,
    RenameCaseRequest,
)
from .qa import answer_case_question
from .seed import CASE_NAME, LEAKED_MEMO_DOCUMENT, seed_database

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
SEED_CASE_PATH = DATA_DIR / "harborview_case.rl"
ACTIVE_CASE_PATH = DATA_DIR / "active_case.rl"

load_dotenv(PROJECT_ROOT / "backend" / ".env")


def _ensure_active_case() -> RedStringDB:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SEED_CASE_PATH.exists():
        seeded = seed_database(SEED_CASE_PATH, include_leaked_memo=False)
        seeded.close()
    if not ACTIVE_CASE_PATH.exists():
        shutil.copy2(SEED_CASE_PATH, ACTIVE_CASE_PATH)
    return RedStringDB(ACTIVE_CASE_PATH, case_name=CASE_NAME)


db: RedStringDB | None = None


def get_db() -> RedStringDB:
    global db
    if db is None:
        db = _ensure_active_case()
    return db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global db
    get_db()
    yield
    if db is not None:
        db.close(shutdown_executor=True)
        db = None


app = FastAPI(
    title="RedString API",
    description="Investigative Research & Due Diligence Corkboard powered by Relate by Neo4j",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    active = get_db()
    return HealthResponse(
        status="ok",
        relate_version=getattr(relate, "__version__", "1.6.0"),
        active_case=active.case_name,
        gemini_configured=is_gemini_configured(),
        gemini_model=get_gemini_model(),
    )


@app.get("/api/graph", response_model=GraphResponse)
def get_graph() -> GraphResponse:
    return get_db().get_full_graph()


@app.get("/api/node/{node_id}", response_model=NodeEvidenceResponse)
def get_node_evidence(node_id: str) -> NodeEvidenceResponse:
    result = get_db().get_entity_evidence(node_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Node '{node_id}' not found")
    return result


@app.get("/api/path", response_model=PathResponse)
def find_path(
    source: str = Query(..., description="Source entity ID"),
    target: str = Query(..., description="Target entity ID"),
    max_hops: int = Query(5, ge=1, le=6),
) -> PathResponse:
    return get_db().find_hidden_link(source_id=source, target_id=target, max_hops=max_hops)


@app.get("/api/red-flags", response_model=RedFlagsResponse)
def red_flags() -> RedFlagsResponse:
    return get_db().detect_red_flags()


@app.post("/api/ingest/text", response_model=IngestResponse)
def ingest_text(payload: IngestTextRequest) -> IngestResponse:
    active = get_db()
    context = active.get_existing_context_for_extraction()
    extraction, mode = extract_document(
        title=payload.title,
        text=payload.text,
        existing_context=context,
    )
    doc_id = slugify_id("doc", f"{payload.title}_{uuid.uuid4().hex[:6]}")
    return active.upsert_document_extraction(
        doc_id=doc_id,
        title=payload.title,
        date=payload.date,
        source_type=payload.source_type,
        text=payload.text,
        extraction=extraction,
        mode=mode,
    )


def _extract_text_from_bytes(filename: str, raw_bytes: bytes) -> str:
    if filename.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw_bytes))
        extracted_pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(extracted_pages).strip()
    return raw_bytes.decode("utf-8", errors="replace").strip()


@app.post("/api/ingest/file", response_model=IngestResponse)
async def ingest_file(
    file: UploadFile = File(...),
    title: str = Form(default=""),
    date: str = Form(default="2026-03-26"),
    source_type: str = Form(default="Uploaded File"),
) -> IngestResponse:
    filename = file.filename or "uploaded_document.txt"
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        text = _extract_text_from_bytes(filename, raw_bytes)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse file '{filename}': {exc}") from exc

    if len(text) < 10:
        raise HTTPException(status_code=400, detail=f"Not enough readable text extracted from '{filename}'.")

    doc_title = title.strip() or Path(filename).stem.replace("_", " ").replace("-", " ").title()
    active = get_db()
    context = active.get_existing_context_for_extraction()
    extraction, mode = extract_document(title=doc_title, text=text, existing_context=context)
    doc_id = slugify_id("doc", f"{doc_title}_{uuid.uuid4().hex[:6]}")
    return active.upsert_document_extraction(
        doc_id=doc_id,
        title=doc_title,
        date=date,
        source_type=source_type,
        text=text,
        extraction=extraction,
        mode=mode,
    )


@app.post("/api/ingest/files", response_model=BatchIngestResponse)
async def ingest_files_batch(
    files: list[UploadFile] = File(...),
    date: str = Form(default="2026-03-26"),
    source_type: str = Form(default="Uploaded Document"),
) -> BatchIngestResponse:
    """Ingest multiple PDF, TXT, or Markdown files in sequence so entities & claims cross-link across files."""
    if not files:
        raise HTTPException(status_code=400, detail="Please select at least one file to upload.")

    active = get_db()
    results: list[IngestResponse] = []
    errors: list[str] = []
    all_highlights: list[str] = []
    all_logs = []

    for upload in files:
        filename = upload.filename or "uploaded_document.txt"
        try:
            raw_bytes = await upload.read()
            if not raw_bytes:
                errors.append(f"{filename}: file is empty")
                continue
            text = _extract_text_from_bytes(filename, raw_bytes)
            if len(text) < 10:
                errors.append(f"{filename}: not enough readable text (scanned image PDF?)")
                continue

            doc_title = Path(filename).stem.replace("_", " ").replace("-", " ").title()
            # Re-fetch existing graph context on each file so file #2/#3 cross-link with file #1!
            context = active.get_existing_context_for_extraction()
            extraction, mode = extract_document(title=doc_title, text=text, existing_context=context)
            doc_id = slugify_id("doc", f"{doc_title}_{uuid.uuid4().hex[:6]}")
            res = active.upsert_document_extraction(
                doc_id=doc_id,
                title=doc_title,
                date=date,
                source_type=source_type,
                text=text,
                extraction=extraction,
                mode=mode,
            )
            results.append(res)
            all_highlights.extend(res.highlight_node_ids)
            all_logs.extend(res.cypher_log)
        except Exception as exc:
            errors.append(f"{filename}: {exc}")

    if not results and errors:
        raise HTTPException(status_code=400, detail="; ".join(errors))

    return BatchIngestResponse(
        files_processed=len(results),
        results=results,
        errors=errors,
        total_added_entities=sum(r.added_entities for r in results),
        total_added_relationships=sum(r.added_relationships for r in results),
        total_added_claims=sum(r.added_claims for r in results),
        total_added_contradictions=sum(r.added_contradictions for r in results),
        highlight_node_ids=list(dict.fromkeys(all_highlights)),
        cypher_log=all_logs,
    )


@app.patch("/api/case/rename", response_model=GraphResponse)
def rename_case(payload: RenameCaseRequest) -> GraphResponse:
    """Rename the active investigation (used in UI header and exported `.rl` filename)."""
    active = get_db()
    active.case_name = payload.case_name.strip()
    return active.get_full_graph()


@app.post("/api/demo/drop-leaked-memo", response_model=IngestResponse)
def drop_leaked_memo() -> IngestResponse:
    """One-click demo reveal: ingests the holdback whistleblower memo into the active `.rl` case."""
    active = get_db()
    doc = LEAKED_MEMO_DOCUMENT
    return active.upsert_document_extraction(
        doc_id=doc["doc_id"],
        title=doc["title"],
        date=doc["date"],
        source_type=doc["source_type"],
        text=doc["text"],
        extraction=doc["extraction"],
        mode="demo_fixture",
    )


@app.post("/api/demo/reset", response_model=GraphResponse)
def reset_demo_case() -> GraphResponse:
    """Reset the active case back to the clean 5-document Harborview investigation."""
    active = get_db()
    active.close()
    if not SEED_CASE_PATH.exists():
        seeded = seed_database(SEED_CASE_PATH, include_leaked_memo=False)
        seeded.close()
    shutil.copy2(SEED_CASE_PATH, ACTIVE_CASE_PATH)
    active.reopen(ACTIVE_CASE_PATH, case_name=CASE_NAME)
    return active.get_full_graph()


@app.post("/api/case/new", response_model=GraphResponse)
def new_blank_case(case_name: str = Query(default="Untitled Investigation")) -> GraphResponse:
    """Create a fresh, completely empty `.rl` caseboard so the user can build from scratch."""
    active = get_db()
    active.close()
    if ACTIVE_CASE_PATH.exists():
        ACTIVE_CASE_PATH.unlink()
    for suffix in (".wal", ".lock", "-wal", "-shm"):
        sidecar = Path(str(ACTIVE_CASE_PATH) + suffix)
        if sidecar.exists():
            sidecar.unlink()
    active.reopen(ACTIVE_CASE_PATH, case_name=case_name.strip() or "Untitled Investigation")
    return active.get_full_graph()


@app.post("/api/ask", response_model=AskResponse)
def ask_case(payload: AskRequest) -> AskResponse:
    return answer_case_question(get_db(), payload.question)


@app.get("/api/case/export")
def export_case_file() -> FileResponse:
    """Download the live portable single-file `.rl` Relate graph store with a unique timestamped name."""
    active = get_db()
    safe_case = re.sub(r"[^a-z0-9]+", "_", active.case_name.lower()).strip("_") or "redstring_case"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    download_name = f"{safe_case}_{stamp}.rl"
    export_dir = Path(tempfile.gettempdir()) / "redstring_exports"
    export_path = active.export_snapshot(export_dir / download_name)
    return FileResponse(
        path=str(export_path),
        media_type="application/octet-stream",
        filename=download_name,
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/case/import", response_model=GraphResponse)
async def import_case_file(file: UploadFile = File(...)) -> GraphResponse:
    """Load an external `.rl` Relate graph file into RedString."""
    filename = file.filename or "imported_case.rl"
    if not re.search(r"\.rl(-\d+)?$", filename.lower()):
        raise HTTPException(status_code=400, detail="Please upload a valid Relate `.rl` database file.")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded `.rl` file is empty.")

    uploads_dir = DATA_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = uploads_dir / f"validate_{uuid.uuid4().hex[:8]}.rl"
    tmp_path.write_bytes(raw_bytes)

    # Validate it opens cleanly as a Relate graph before swapping active case
    try:
        test_conn = relate.connect(str(tmp_path))
        test_conn.execute("MATCH (n) RETURN count(n) AS cnt").data()
        test_conn.close()
    except Exception as exc:
        tmp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Invalid Relate `.rl` file: {exc}") from exc

    active = get_db()
    active.close()
    shutil.move(str(tmp_path), str(ACTIVE_CASE_PATH))
    pretty_name = Path(filename).stem.replace("_", " ").replace("-", " ").title()
    active.reopen(ACTIVE_CASE_PATH, case_name=pretty_name)
    return active.get_full_graph()
