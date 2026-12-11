"""Pydantic schemas for RedString API, Relate graph serialization, and Gemini extraction."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


EntityLabel = Literal["Person", "Organization", "Event", "Document", "Claim"]


class CypherLogEntry(BaseModel):
    purpose: str
    query: str
    params: dict[str, Any] = Field(default_factory=dict)
    duration_ms: float
    row_count: int


class GraphNode(BaseModel):
    id: str
    label: str
    name: str
    properties: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    type: str
    properties: dict[str, Any] = Field(default_factory=dict)


class GraphStats(BaseModel):
    total_nodes: int
    total_edges: int
    by_label: dict[str, int] = Field(default_factory=dict)


class GraphResponse(BaseModel):
    case_name: str
    active_file: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    stats: GraphStats
    is_demo_case: bool
    leaked_memo_ingested: bool
    cypher_log: list[CypherLogEntry] = Field(default_factory=list)


class EvidenceQuote(BaseModel):
    doc_id: Optional[str] = None
    doc_title: Optional[str] = None
    doc_date: Optional[str] = None
    relationship: str
    direction: Literal["outgoing", "incoming"]
    other_id: str
    other_name: str
    other_label: str
    quote: Optional[str] = None
    date: Optional[str] = None
    amount: Optional[str] = None
    reason: Optional[str] = None


class NodeEvidenceResponse(BaseModel):
    node: GraphNode
    connections: list[EvidenceQuote]
    documents: list[GraphNode]
    cypher_log: list[CypherLogEntry] = Field(default_factory=list)


class PathStep(BaseModel):
    source_id: str
    source_name: str
    target_id: str
    target_name: str
    rel_type: str
    quote: Optional[str] = None
    doc_id: Optional[str] = None
    doc_title: Optional[str] = None
    amount: Optional[str] = None
    date: Optional[str] = None


class PathResponse(BaseModel):
    found: bool
    source_id: str
    target_id: str
    hops: int
    node_ids: list[str] = Field(default_factory=list)
    edge_ids: list[str] = Field(default_factory=list)
    steps: list[PathStep] = Field(default_factory=list)
    summary: str
    cypher_log: list[CypherLogEntry] = Field(default_factory=list)


class ContradictionFlag(BaseModel):
    claim1_id: str
    claim1_statement: str
    doc1_id: Optional[str] = None
    doc1_title: Optional[str] = None
    claim2_id: str
    claim2_statement: str
    doc2_id: Optional[str] = None
    doc2_title: Optional[str] = None
    reason: str
    severity: Literal["high", "medium"] = "high"
    highlight_node_ids: list[str] = Field(default_factory=list)


class BridgeFlag(BaseModel):
    node_id: str
    name: str
    label: str
    role: Optional[str] = None
    degree: int
    neighbor_types: list[str] = Field(default_factory=list)
    neighbor_ids: list[str] = Field(default_factory=list)
    reason: str


class SingleSourceClaimFlag(BaseModel):
    claim_id: str
    statement: str
    doc_id: Optional[str] = None
    doc_title: Optional[str] = None
    about_names: list[str] = Field(default_factory=list)
    highlight_node_ids: list[str] = Field(default_factory=list)


class RedFlagsResponse(BaseModel):
    contradictions: list[ContradictionFlag]
    bridges: list[BridgeFlag]
    single_source_claims: list[SingleSourceClaimFlag]
    total_flags: int
    cypher_log: list[CypherLogEntry] = Field(default_factory=list)


# --- Extraction & Ingestion Schemas ---


class ExtractedEntity(BaseModel):
    id: Optional[str] = Field(
        default=None,
        description="Existing entity id if matching a known entity, or short snake_case id like 'person_jane_doe'",
    )
    label: Literal["Person", "Organization", "Event"]
    name: str
    role: Optional[str] = None
    org_type: Optional[str] = None
    jurisdiction: Optional[str] = None
    date: Optional[str] = None
    location: Optional[str] = None
    mention_quote: Optional[str] = Field(
        default=None, description="Short verbatim quote from the document mentioning this entity"
    )


class ExtractedRelationship(BaseModel):
    source_name: str
    target_name: str
    rel_type: str = Field(
        description="UPPER_SNAKE_CASE verb e.g. WORKS_FOR, PAID, MET_WITH, SECRETLY_MET, CONTROLS, SUBCONTRACTED_TO, TRANSFERRED_TO, AWARDED_TO, LOBBIED_FOR, MANAGES, ATTENDED, PROTESTED"
    )
    evidence_quote: str = Field(description="Short verbatim quote supporting this relationship")
    date: Optional[str] = None
    amount: Optional[str] = None


class ExtractedClaim(BaseModel):
    id: Optional[str] = None
    statement: str
    about_names: list[str] = Field(default_factory=list)
    evidence_quote: str
    date_claimed: Optional[str] = None
    confidence: Literal["high", "medium", "low"] = "medium"


class ExtractedContradiction(BaseModel):
    new_claim_statement: str
    existing_claim_id: str
    reason: str


class DocumentExtractionResult(BaseModel):
    entities: list[ExtractedEntity] = Field(default_factory=list)
    relationships: list[ExtractedRelationship] = Field(default_factory=list)
    claims: list[ExtractedClaim] = Field(default_factory=list)
    contradictions: list[ExtractedContradiction] = Field(default_factory=list)


class IngestTextRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    text: str = Field(..., min_length=10)
    date: str = Field(default="2026-03-26")
    source_type: str = Field(default="Document")


class IngestResponse(BaseModel):
    doc_id: str
    doc_title: str
    mode: Literal["gemini", "demo_fixture", "heuristic"]
    added_entities: int
    added_relationships: int
    added_claims: int
    added_contradictions: int
    highlight_node_ids: list[str] = Field(default_factory=list)
    cypher_log: list[CypherLogEntry] = Field(default_factory=list)


class BatchIngestResponse(BaseModel):
    files_processed: int
    results: list[IngestResponse] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    total_added_entities: int = 0
    total_added_relationships: int = 0
    total_added_claims: int = 0
    total_added_contradictions: int = 0
    highlight_node_ids: list[str] = Field(default_factory=list)
    cypher_log: list[CypherLogEntry] = Field(default_factory=list)


class RenameCaseRequest(BaseModel):
    case_name: str = Field(..., min_length=1, max_length=120)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)


class Citation(BaseModel):
    doc_id: str
    doc_title: str
    quote: Optional[str] = None


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    highlight_node_ids: list[str] = Field(default_factory=list)
    mode: Literal["gemini", "graph_fallback"]
    cypher_log: list[CypherLogEntry] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    relate_version: str
    active_case: str
    gemini_configured: bool
    gemini_model: str
