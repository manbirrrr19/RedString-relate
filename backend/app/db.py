"""Relate embedded graph database layer for RedString."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional, TypeVar

import relate

from .models import (
    BridgeFlag,
    ContradictionFlag,
    CypherLogEntry,
    DocumentExtractionResult,
    EvidenceQuote,
    GraphEdge,
    GraphNode,
    GraphResponse,
    GraphStats,
    IngestResponse,
    NodeEvidenceResponse,
    PathResponse,
    PathStep,
    RedFlagsResponse,
    SingleSourceClaimFlag,
)

ALLOWED_LABELS = {"Person", "Organization", "Event", "Document", "Claim"}

NON_INVESTIGATIVE_RELS = {"MENTIONS", "ASSERTS", "ABOUT"}


def sanitize_label(label: str) -> str:
    cleaned = label.strip()
    if cleaned in ALLOWED_LABELS:
        return cleaned
    mapping = {
        "person": "Person",
        "organization": "Organization",
        "org": "Organization",
        "company": "Organization",
        "event": "Event",
        "document": "Document",
        "doc": "Document",
        "claim": "Claim",
    }
    return mapping.get(cleaned.lower(), "Organization")


def sanitize_rel_type(rel_type: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", rel_type.strip()).strip("_").upper()
    if not cleaned or cleaned[0].isdigit():
        return "RELATED_TO"
    return cleaned[:48]


def slugify_id(prefix: str, text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower().strip()).strip("_")
    slug = slug[:48] or "item"
    return f"{prefix.lower()}_{slug}"


def _node_display_name(label: str, props: dict[str, Any]) -> str:
    if label == "Document":
        return str(props.get("title") or props.get("name") or props.get("id") or "Document")
    if label == "Claim":
        stmt = str(props.get("statement") or props.get("name") or props.get("id") or "Claim")
        return stmt if len(stmt) <= 72 else stmt[:69] + "..."
    return str(props.get("name") or props.get("title") or props.get("id") or label)


_T = TypeVar("_T")


class RedStringDB:
    """Thread-safe wrapper over a single portable Relate `.rl` graph database file.

    Relate connections are strictly thread-affine (DB-API threadsafety = 1), so all
    connection creation, queries, flushes, and closes are marshalled onto a single
    dedicated worker thread.
    """

    def __init__(self, db_path: Path, case_name: str = "The Harborview Transit Contract"):
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="relate-db")
        self._worker_tid: int = self._executor.submit(threading.get_ident).result()
        self.db_path = Path(db_path)
        self.case_name = case_name
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = self._run_on_db_thread(lambda: relate.connect(str(self.db_path)))

    def _run_on_db_thread(self, fn: Callable[[], _T]) -> _T:
        if threading.get_ident() == self._worker_tid:
            return fn()
        return self._executor.submit(fn).result()

    def close(self, shutdown_executor: bool = False) -> None:
        def _close() -> None:
            if not self._conn.closed:
                self._conn.flush()
                self._conn.close()

        self._run_on_db_thread(_close)
        if shutdown_executor:
            self._executor.shutdown(wait=True)

    def reopen(self, new_path: Optional[Path] = None, case_name: Optional[str] = None) -> None:
        def _reopen() -> None:
            if not self._conn.closed:
                self._conn.flush()
                self._conn.close()
            if new_path is not None:
                self.db_path = Path(new_path)
            if case_name is not None:
                self.case_name = case_name
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = relate.connect(str(self.db_path))

        self._run_on_db_thread(_reopen)

    def flush(self) -> None:
        self._run_on_db_thread(self._conn.flush)

    def execute_logged(
        self,
        query: str,
        params: Optional[dict[str, Any]] = None,
        purpose: str = "Cypher query",
        log: Optional[list[CypherLogEntry]] = None,
    ) -> list[dict[str, Any]]:
        def _exec() -> list[dict[str, Any]]:
            t0 = time.perf_counter()
            cursor = self._conn.execute(query, params or {})
            rows = cursor.data()
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            if log is not None:
                log.append(
                    CypherLogEntry(
                        purpose=purpose,
                        query=" ".join(line.strip() for line in query.strip().splitlines()),
                        params={
                            k: (v[:80] + "..." if isinstance(v, str) and len(v) > 80 else v)
                            for k, v in (params or {}).items()
                        },
                        duration_ms=elapsed_ms,
                        row_count=len(rows),
                    )
                )
            return rows

        return self._run_on_db_thread(_exec)

    def is_empty(self) -> bool:
        rows = self.execute_logged("MATCH (n) RETURN count(n) AS cnt")
        return not rows or int(rows[0].get("cnt", 0)) == 0

    def has_document(self, doc_id: str) -> bool:
        rows = self.execute_logged(
            "MATCH (d:Document {id: $doc_id}) RETURN count(d) AS cnt",
            {"doc_id": doc_id},
        )
        return bool(rows and int(rows[0].get("cnt", 0)) > 0)

    def get_full_graph(self) -> GraphResponse:
        log: list[CypherLogEntry] = []
        node_rows = self.execute_logged(
            """
            MATCH (n)
            RETURN labels(n) AS labels, properties(n) AS props
            """,
            purpose="Load all corkboard nodes from Relate",
            log=log,
        )
        edge_rows = self.execute_logged(
            """
            MATCH (a)-[r]->(b)
            RETURN a.id AS source, b.id AS target, type(r) AS rel_type, properties(r) AS props
            """,
            purpose="Load all corkboard relationships from Relate",
            log=log,
        )

        nodes: list[GraphNode] = []
        by_label: dict[str, int] = {}
        leaked_memo_ingested = False
        has_demo_seed_doc = False

        for row in node_rows:
            labels = row.get("labels") or ["Entity"]
            label = labels[0]
            props = dict(row.get("props") or {})
            nid = str(props.get("id", ""))
            if not nid:
                continue
            if nid == "doc_leaked_memo":
                leaked_memo_ingested = True
            if nid == "doc_council_minutes":
                has_demo_seed_doc = True
            by_label[label] = by_label.get(label, 0) + 1
            nodes.append(
                GraphNode(
                    id=nid,
                    label=label,
                    name=_node_display_name(label, props),
                    properties=props,
                )
            )

        edges: list[GraphEdge] = []
        seen_edge_ids: dict[str, int] = {}
        for row in edge_rows:
            src = str(row.get("source") or "")
            tgt = str(row.get("target") or "")
            rtype = str(row.get("rel_type") or "RELATED_TO")
            props = dict(row.get("props") or {})
            if not src or not tgt:
                continue
            base_id = f"{src}__{rtype}__{tgt}"
            count = seen_edge_ids.get(base_id, 0)
            seen_edge_ids[base_id] = count + 1
            eid = base_id if count == 0 else f"{base_id}__{count}"
            edges.append(
                GraphEdge(
                    id=eid,
                    source=src,
                    target=tgt,
                    type=rtype,
                    properties=props,
                )
            )

        return GraphResponse(
            case_name=self.case_name,
            active_file=self.db_path.name,
            nodes=nodes,
            edges=edges,
            stats=GraphStats(
                total_nodes=len(nodes),
                total_edges=len(edges),
                by_label=by_label,
            ),
            is_demo_case=has_demo_seed_doc and self.case_name == "The Harborview Transit Contract",
            leaked_memo_ingested=leaked_memo_ingested,
            cypher_log=log,
        )

    def get_entity_evidence(self, node_id: str) -> Optional[NodeEvidenceResponse]:
        log: list[CypherLogEntry] = []
        rows = self.execute_logged(
            "MATCH (n {id: $node_id}) RETURN labels(n) AS labels, properties(n) AS props",
            {"node_id": node_id},
            purpose="Fetch inspected node properties",
            log=log,
        )
        if not rows:
            return None

        label = (rows[0].get("labels") or ["Entity"])[0]
        props = dict(rows[0].get("props") or {})
        node = GraphNode(
            id=node_id,
            label=label,
            name=_node_display_name(label, props),
            properties=props,
        )

        # Fetch doc lookup map for enriching doc_id references on investigative edges
        doc_rows = self.execute_logged(
            "MATCH (d:Document) RETURN d.id AS id, d.title AS title, d.date AS date",
            purpose="Resolve source document titles for evidence citations",
            log=log,
        )
        doc_map = {r["id"]: r for r in doc_rows if r.get("id")}

        out_rows = self.execute_logged(
            """
            MATCH (n {id: $node_id})-[r]->(m)
            RETURN type(r) AS rel_type, properties(r) AS rprops,
                   m.id AS other_id, labels(m) AS other_labels, properties(m) AS other_props
            """,
            {"node_id": node_id},
            purpose="Fetch outgoing connections and verbatim evidence quotes",
            log=log,
        )
        in_rows = self.execute_logged(
            """
            MATCH (m)-[r]->(n {id: $node_id})
            RETURN type(r) AS rel_type, properties(r) AS rprops,
                   m.id AS other_id, labels(m) AS other_labels, properties(m) AS other_props
            """,
            {"node_id": node_id},
            purpose="Fetch incoming connections and source documents",
            log=log,
        )

        connections: list[EvidenceQuote] = []
        related_docs: dict[str, GraphNode] = {}

        for direction, edge_list in (("outgoing", out_rows), ("incoming", in_rows)):
            for r in edge_list:
                other_id = str(r.get("other_id") or "")
                other_label = (r.get("other_labels") or ["Entity"])[0]
                other_props = dict(r.get("other_props") or {})
                rprops = dict(r.get("rprops") or {})

                doc_id = rprops.get("doc_id")
                if not doc_id and other_label == "Document":
                    doc_id = other_id
                doc_meta = doc_map.get(doc_id) if doc_id else None

                if other_label == "Document":
                    related_docs[other_id] = GraphNode(
                        id=other_id,
                        label="Document",
                        name=_node_display_name("Document", other_props),
                        properties=other_props,
                    )

                connections.append(
                    EvidenceQuote(
                        doc_id=doc_id,
                        doc_title=doc_meta.get("title") if doc_meta else (
                            other_props.get("title") if other_label == "Document" else None
                        ),
                        doc_date=doc_meta.get("date") if doc_meta else (
                            other_props.get("date") if other_label == "Document" else None
                        ),
                        relationship=str(r.get("rel_type") or "RELATED_TO"),
                        direction=direction,
                        other_id=other_id,
                        other_name=_node_display_name(other_label, other_props),
                        other_label=other_label,
                        quote=rprops.get("evidence_quote") or rprops.get("quote"),
                        date=rprops.get("date"),
                        amount=rprops.get("amount"),
                        reason=rprops.get("reason"),
                    )
                )

        # Also pull full Document nodes referenced via doc_id on investigative edges
        missing_doc_ids = {
            c.doc_id for c in connections if c.doc_id and c.doc_id not in related_docs
        }
        if missing_doc_ids:
            extra_docs = self.execute_logged(
                "MATCH (d:Document) WHERE d.id IN $ids RETURN properties(d) AS props",
                {"ids": list(missing_doc_ids)},
                purpose="Load referenced source documents",
                log=log,
            )
            for row in extra_docs:
                dprops = dict(row.get("props") or {})
                did = str(dprops.get("id") or "")
                if did:
                    related_docs[did] = GraphNode(
                        id=did,
                        label="Document",
                        name=_node_display_name("Document", dprops),
                        properties=dprops,
                    )

        return NodeEvidenceResponse(
            node=node,
            connections=connections,
            documents=list(related_docs.values()),
            cypher_log=log,
        )

    def find_hidden_link(
        self, source_id: str, target_id: str, max_hops: int = 5
    ) -> PathResponse:
        """Find the shortest investigative path between two entities (excluding Document/Claim shortcuts)."""
        log: list[CypherLogEntry] = []
        if source_id == target_id:
            return PathResponse(
                found=False,
                source_id=source_id,
                target_id=target_id,
                hops=0,
                summary="Select two different entities to trace a hidden link.",
                cypher_log=log,
            )

        # Query 1: Prioritize pure investigative chains (Person / Organization / Event only)
        # avoiding trivial co-mention hops through Document or Claim nodes.
        invest_query = f"""
        MATCH p = (a {{id: $source_id}})-[rels*1..{max_hops}]-(b {{id: $target_id}})
        WHERE ALL(n IN nodes(p) WHERE NOT n:Document AND NOT n:Claim)
          AND ALL(r IN relationships(p) WHERE NOT type(r) IN ['MENTIONS', 'ASSERTS', 'ABOUT'])
        WITH p,
             length(p) AS hops,
             reduce(score = 0, r IN relationships(p) |
               score + CASE
                 WHEN type(r) IN ['PAID', 'TRANSFERRED_TO', 'CONTROLS', 'SECRETLY_MET', 'SUBCONTRACTED_TO', 'OWNS'] THEN 0
                 ELSE 1
               END
             ) AS public_weight
        ORDER BY public_weight ASC, hops ASC
        LIMIT 1
        RETURN [n IN nodes(p) | {{id: n.id, name: coalesce(n.name, n.title, n.id), label: labels(n)[0]}}] AS nodes,
               [r IN relationships(p) | {{
                   type: type(r),
                   start: startNode(r).id,
                   end: endNode(r).id,
                   quote: coalesce(r.evidence_quote, r.quote),
                   doc_id: r.doc_id,
                   amount: r.amount,
                   date: r.date
               }}] AS rels
        """
        rows = self.execute_logged(
            invest_query,
            {"source_id": source_id, "target_id": target_id},
            purpose="Find shortest investigative & financial trail (excluding Document co-mentions)",
            log=log,
        )

        # Fallback: if no direct investigative path exists, try unrestricted shortestPath
        if not rows:
            fallback_query = f"""
            MATCH p = shortestPath((a {{id: $source_id}})-[*1..{max_hops}]-(b {{id: $target_id}}))
            RETURN [n IN nodes(p) | {{id: n.id, name: coalesce(n.name, n.title, n.statement, n.id), label: labels(n)[0]}}] AS nodes,
                   [r IN relationships(p) | {{
                       type: type(r),
                       start: startNode(r).id,
                       end: endNode(r).id,
                       quote: coalesce(r.evidence_quote, r.quote),
                       doc_id: r.doc_id,
                       amount: r.amount,
                       date: r.date
                   }}] AS rels
            """
            rows = self.execute_logged(
                fallback_query,
                {"source_id": source_id, "target_id": target_id},
                purpose="Fallback shortestPath across all node types",
                log=log,
            )

        if not rows:
            return PathResponse(
                found=False,
                source_id=source_id,
                target_id=target_id,
                hops=0,
                summary="No connection found within 5 hops. Ingest more documents to uncover hidden links.",
                cypher_log=log,
            )

        path_nodes = rows[0].get("nodes") or []
        path_rels = rows[0].get("rels") or []
        name_by_id = {n["id"]: n["name"] for n in path_nodes}

        doc_rows = self.execute_logged(
            "MATCH (d:Document) RETURN d.id AS id, d.title AS title",
            purpose="Resolve document titles for path evidence",
            log=log,
        )
        doc_titles = {r["id"]: r["title"] for r in doc_rows if r.get("id")}

        steps: list[PathStep] = []
        edge_ids: list[str] = []
        for rel in path_rels:
            s_id = rel["start"]
            t_id = rel["end"]
            rtype = rel["type"]
            edge_ids.append(f"{s_id}__{rtype}__{t_id}")
            doc_id = rel.get("doc_id")
            steps.append(
                PathStep(
                    source_id=s_id,
                    source_name=name_by_id.get(s_id, s_id),
                    target_id=t_id,
                    target_name=name_by_id.get(t_id, t_id),
                    rel_type=rtype,
                    quote=rel.get("quote"),
                    doc_id=doc_id,
                    doc_title=doc_titles.get(doc_id) if doc_id else None,
                    amount=rel.get("amount"),
                    date=rel.get("date"),
                )
            )

        chain_text = " → ".join(n["name"] for n in path_nodes)
        summary = f"Found {len(steps)}-hop trail: {chain_text}"
        return PathResponse(
            found=True,
            source_id=source_id,
            target_id=target_id,
            hops=len(steps),
            node_ids=[n["id"] for n in path_nodes],
            edge_ids=edge_ids,
            steps=steps,
            summary=summary,
            cypher_log=log,
        )

    def detect_red_flags(self) -> RedFlagsResponse:
        """Run Cypher analytics over the Relate graph to flag contradictions, bridges, and uncorroborated claims."""
        log: list[CypherLogEntry] = []

        # 1. Contradictions between Claims
        contradiction_rows = self.execute_logged(
            """
            MATCH (c1:Claim)-[r:CONTRADICTS]->(c2:Claim)
            OPTIONAL MATCH (d1:Document)-[:ASSERTS]->(c1)
            OPTIONAL MATCH (d2:Document)-[:ASSERTS]->(c2)
            OPTIONAL MATCH (c1)-[:ABOUT]->(e1)
            OPTIONAL MATCH (c2)-[:ABOUT]->(e2)
            RETURN c1.id AS c1_id, c1.statement AS c1_stmt,
                   d1.id AS d1_id, d1.title AS d1_title,
                   c2.id AS c2_id, c2.statement AS c2_stmt,
                   d2.id AS d2_id, d2.title AS d2_title,
                   r.reason AS reason,
                   collect(DISTINCT e1.id) + collect(DISTINCT e2.id) AS about_ids
            """,
            purpose="Detect contradicting claims across source documents",
            log=log,
        )
        contradictions: list[ContradictionFlag] = []
        for row in contradiction_rows:
            hl = [
                x
                for x in [
                    row.get("c1_id"),
                    row.get("c2_id"),
                    row.get("d1_id"),
                    row.get("d2_id"),
                    *(row.get("about_ids") or []),
                ]
                if x
            ]
            contradictions.append(
                ContradictionFlag(
                    claim1_id=str(row["c1_id"]),
                    claim1_statement=str(row["c1_stmt"]),
                    doc1_id=row.get("d1_id"),
                    doc1_title=row.get("d1_title"),
                    claim2_id=str(row["c2_id"]),
                    claim2_statement=str(row["c2_stmt"]),
                    doc2_id=row.get("d2_id"),
                    doc2_title=row.get("d2_title"),
                    reason=str(row.get("reason") or "Conflicting factual statements across documents."),
                    severity="high",
                    highlight_node_ids=list(dict.fromkeys(hl)),
                )
            )

        # 2. Bridge Intermediaries (entities with high investigative connectivity across neighbors)
        bridge_rows = self.execute_logged(
            """
            MATCH (n)-[r]-(m)
            WHERE (n:Person OR n:Organization)
              AND NOT m:Document AND NOT m:Claim
              AND NOT type(r) IN ['MENTIONS', 'ASSERTS', 'ABOUT']
            WITH n,
                 count(DISTINCT m) AS degree,
                 collect(DISTINCT labels(m)[0]) AS neighbor_types,
                 collect(DISTINCT m.id) AS neighbor_ids,
                 collect(DISTINCT type(r)) AS rel_types
            WHERE degree >= 3
            RETURN n.id AS id, n.name AS name, labels(n)[0] AS label,
                   coalesce(n.role, n.org_type) AS role,
                   degree, neighbor_types, neighbor_ids, rel_types
            ORDER BY degree DESC
            LIMIT 5
            """,
            purpose="Identify high-centrality bridge intermediaries connecting separate clusters",
            log=log,
        )
        bridges: list[BridgeFlag] = []
        for row in bridge_rows:
            rel_list = ", ".join(row.get("rel_types") or [])
            bridges.append(
                BridgeFlag(
                    node_id=str(row["id"]),
                    name=str(row["name"]),
                    label=str(row["label"]),
                    role=row.get("role"),
                    degree=int(row["degree"]),
                    neighbor_types=list(row.get("neighbor_types") or []),
                    neighbor_ids=list(row.get("neighbor_ids") or []),
                    reason=f"Bridges {row['degree']} entities via {rel_list}",
                )
            )

        # 3. Single-source uncorroborated claims
        single_rows = self.execute_logged(
            """
            MATCH (d:Document)-[:ASSERTS]->(c:Claim)
            OPTIONAL MATCH (c)-[:ABOUT]->(e)
            WITH c,
                 collect(DISTINCT d.id) AS doc_ids,
                 collect(DISTINCT d.title) AS doc_titles,
                 collect(DISTINCT e.name) AS about_names,
                 collect(DISTINCT e.id) AS about_ids
            WHERE size(doc_ids) = 1
            RETURN c.id AS claim_id, c.statement AS statement,
                   doc_ids[0] AS doc_id, doc_titles[0] AS doc_title,
                   about_names, about_ids
            """,
            purpose="Flag single-source claims lacking independent corroboration",
            log=log,
        )
        single_source_claims: list[SingleSourceClaimFlag] = []
        for row in single_rows:
            hl = [
                x
                for x in [row.get("claim_id"), row.get("doc_id"), *(row.get("about_ids") or [])]
                if x
            ]
            single_source_claims.append(
                SingleSourceClaimFlag(
                    claim_id=str(row["claim_id"]),
                    statement=str(row["statement"]),
                    doc_id=row.get("doc_id"),
                    doc_title=row.get("doc_title"),
                    about_names=[x for x in (row.get("about_names") or []) if x],
                    highlight_node_ids=list(dict.fromkeys(hl)),
                )
            )

        total_flags = len(contradictions) + len(bridges) + len(single_source_claims)
        return RedFlagsResponse(
            contradictions=contradictions,
            bridges=bridges,
            single_source_claims=single_source_claims,
            total_flags=total_flags,
            cypher_log=log,
        )

    def get_existing_context_for_extraction(self) -> dict[str, Any]:
        """Return existing entities and claims so Gemini can deduplicate names and spot contradictions."""
        entities = self.execute_logged(
            """
            MATCH (n)
            WHERE n:Person OR n:Organization OR n:Event
            RETURN n.id AS id, labels(n)[0] AS label, n.name AS name,
                   coalesce(n.role, n.org_type, '') AS detail
            """
        )
        claims = self.execute_logged(
            """
            MATCH (c:Claim)
            OPTIONAL MATCH (d:Document)-[:ASSERTS]->(c)
            RETURN c.id AS id, c.statement AS statement, d.title AS doc_title
            """
        )
        return {"entities": entities, "claims": claims}

    def upsert_document_extraction(
        self,
        doc_id: str,
        title: str,
        date: str,
        source_type: str,
        text: str,
        extraction: DocumentExtractionResult,
        mode: str = "gemini",
    ) -> IngestResponse:
        """Persist a Document and its extracted entities, relationships, claims, and contradictions into Relate."""
        log: list[CypherLogEntry] = []
        highlight_ids: list[str] = [doc_id]

        def _upsert() -> IngestResponse:
            # 1. Merge Document node
            self.execute_logged(
                """
                MERGE (d:Document {id: $id})
                SET d.title = $title,
                    d.date = $date,
                    d.source_type = $source_type,
                    d.text = $text
                """,
                {
                    "id": doc_id,
                    "title": title,
                    "date": date,
                    "source_type": source_type,
                    "text": text,
                },
                purpose=f"Upsert Document node '{title}'",
                log=log,
            )

            # Build existing name -> id map for deduplication
            existing = self.execute_logged(
                "MATCH (n) WHERE n:Person OR n:Organization OR n:Event RETURN n.id AS id, n.name AS name, labels(n)[0] AS label"
            )
            name_to_id: dict[str, str] = {
                str(r["name"]).lower().strip(): str(r["id"]) for r in existing if r.get("name")
            }

            # 2. Merge Entities + MENTIONS edges
            added_entities = 0
            for ent in extraction.entities:
                lbl = sanitize_label(ent.label)
                norm_name = ent.name.strip()
                if not norm_name:
                    continue
                eid = ent.id or name_to_id.get(norm_name.lower()) or slugify_id(lbl, norm_name)
                name_to_id[norm_name.lower()] = eid
                highlight_ids.append(eid)

                props: dict[str, Any] = {"id": eid, "name": norm_name}
                set_clauses = ["n.name = $name"]
                for field_name in ("role", "org_type", "jurisdiction", "date", "location"):
                    val = getattr(ent, field_name, None)
                    if val:
                        props[field_name] = val
                        set_clauses.append(f"n.{field_name} = ${field_name}")

                self.execute_logged(
                    f"MERGE (n:{lbl} {{id: $id}}) SET {', '.join(set_clauses)}",
                    props,
                    purpose=f"Upsert {lbl} entity '{norm_name}'",
                    log=log,
                )
                self.execute_logged(
                    """
                    MATCH (d:Document {id: $doc_id}), (n {id: $eid})
                    MERGE (d)-[r:MENTIONS]->(n)
                    SET r.quote = coalesce($quote, r.quote), r.doc_id = $doc_id
                    """,
                    {"doc_id": doc_id, "eid": eid, "quote": ent.mention_quote},
                    purpose=f"Link Document to mentioned entity '{norm_name}'",
                    log=log,
                )
                added_entities += 1

            # 3. Merge investigative Relationships
            added_rels = 0
            for rel in extraction.relationships:
                s_id = name_to_id.get(rel.source_name.lower().strip())
                t_id = name_to_id.get(rel.target_name.lower().strip())
                if not s_id or not t_id or s_id == t_id:
                    continue
                rtype = sanitize_rel_type(rel.rel_type)
                rel_props: dict[str, Any] = {
                    "s_id": s_id,
                    "t_id": t_id,
                    "doc_id": doc_id,
                    "evidence_quote": rel.evidence_quote,
                }
                set_parts = ["r.evidence_quote = $evidence_quote", "r.doc_id = $doc_id"]
                if rel.date:
                    rel_props["date"] = rel.date
                    set_parts.append("r.date = $date")
                if rel.amount:
                    rel_props["amount"] = rel.amount
                    set_parts.append("r.amount = $amount")

                self.execute_logged(
                    f"""
                    MATCH (a {{id: $s_id}}), (b {{id: $t_id}})
                    MERGE (a)-[r:{rtype} {{doc_id: $doc_id}}]->(b)
                    SET {', '.join(set_parts)}
                    """,
                    rel_props,
                    purpose=f"Link {rel.source_name} -[{rtype}]-> {rel.target_name}",
                    log=log,
                )
                added_rels += 1

            # 4. Merge Claims + ASSERTS + ABOUT edges
            added_claims = 0
            claim_stmt_to_id: dict[str, str] = {}
            for idx, clm in enumerate(extraction.claims):
                cid = clm.id or slugify_id(f"claim_{doc_id}_{idx}", clm.statement[:36])
                claim_stmt_to_id[clm.statement.strip().lower()] = cid
                highlight_ids.append(cid)
                self.execute_logged(
                    """
                    MERGE (c:Claim {id: $id})
                    SET c.statement = $statement,
                        c.date_claimed = $date_claimed,
                        c.confidence = $confidence
                    """,
                    {
                        "id": cid,
                        "statement": clm.statement,
                        "date_claimed": clm.date_claimed or date,
                        "confidence": clm.confidence,
                    },
                    purpose="Upsert extracted Claim node",
                    log=log,
                )
                self.execute_logged(
                    """
                    MATCH (d:Document {id: $doc_id}), (c:Claim {id: $cid})
                    MERGE (d)-[r:ASSERTS]->(c)
                    SET r.quote = $quote, r.doc_id = $doc_id
                    """,
                    {"doc_id": doc_id, "cid": cid, "quote": clm.evidence_quote},
                    purpose="Link Document -[:ASSERTS]-> Claim",
                    log=log,
                )
                for about_name in clm.about_names:
                    aid = name_to_id.get(about_name.lower().strip())
                    if aid:
                        self.execute_logged(
                            """
                            MATCH (c:Claim {id: $cid}), (e {id: $aid})
                            MERGE (c)-[:ABOUT]->(e)
                            """,
                            {"cid": cid, "aid": aid},
                            purpose=f"Link Claim -[:ABOUT]-> {about_name}",
                            log=log,
                        )
                added_claims += 1

            # 5. Merge Contradictions
            added_contradictions = 0
            for contra in extraction.contradictions:
                new_cid = claim_stmt_to_id.get(contra.new_claim_statement.strip().lower())
                if not new_cid and claim_stmt_to_id:
                    # Fuzzy prefix fallback
                    for stmt_key, cid_val in claim_stmt_to_id.items():
                        if contra.new_claim_statement.strip().lower()[:30] in stmt_key or stmt_key[:30] in contra.new_claim_statement.strip().lower():
                            new_cid = cid_val
                            break
                if not new_cid:
                    continue
                self.execute_logged(
                    """
                    MATCH (c1:Claim {id: $c1_id}), (c2:Claim {id: $c2_id})
                    MERGE (c1)-[r:CONTRADICTS]->(c2)
                    SET r.reason = $reason, r.doc_id = $doc_id
                    """,
                    {
                        "c1_id": new_cid,
                        "c2_id": contra.existing_claim_id,
                        "reason": contra.reason,
                        "doc_id": doc_id,
                    },
                    purpose=f"Flag CONTRADICTS red flag against {contra.existing_claim_id}",
                    log=log,
                )
                highlight_ids.append(contra.existing_claim_id)
                added_contradictions += 1

            self._conn.flush()

            return IngestResponse(
                doc_id=doc_id,
                doc_title=title,
                mode=mode,  # type: ignore[arg-type]
                added_entities=added_entities,
                added_relationships=added_rels,
                added_claims=added_claims,
                added_contradictions=added_contradictions,
                highlight_node_ids=list(dict.fromkeys(highlight_ids)),
                cypher_log=log,
            )

        return self._run_on_db_thread(_upsert)

    def export_snapshot(self, dest_path: Path) -> Path:
        """Flush WAL/checkpoints and copy the single portable `.rl` file for download."""
        def _export() -> Path:
            self._conn.flush()
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.db_path, dest_path)
            return dest_path

        return self._run_on_db_thread(_export)
