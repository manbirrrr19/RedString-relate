"""Graph-grounded Q&A engine ('Ask the Case') powered by Relate Cypher + Gemini 2.5 Flash."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from pydantic import BaseModel, Field

from .db import RedStringDB
from .extractor import get_gemini_model, is_gemini_configured
from .models import AskResponse, Citation, CypherLogEntry


class _GeminiQASchema(BaseModel):
    answer: str = Field(description="Clear, concise investigative answer citing [Document Title] inline.")
    cited_doc_ids: list[str] = Field(default_factory=list)
    highlight_node_ids: list[str] = Field(default_factory=list)


def _retrieve_graph_context(
    db: RedStringDB, question: str, log: list[CypherLogEntry]
) -> dict[str, Any]:
    """Query Relate for entities, relationships, claims, contradictions, and money trails relevant to the question."""
    q_lower = question.lower()

    all_entities = db.execute_logged(
        """
        MATCH (n)
        WHERE n:Person OR n:Organization OR n:Event
        RETURN n.id AS id, labels(n)[0] AS label, n.name AS name,
               coalesce(n.role, n.org_type, n.location, '') AS detail
        """,
        purpose="Match question keywords against entities in Relate",
        log=log,
    )

    matched_entities = []
    for ent in all_entities:
        name = str(ent.get("name") or "")
        tokens = [t for t in re.split(r"\W+", name.lower()) if len(t) >= 4]
        if name.lower() in q_lower or any(tok in q_lower for tok in tokens):
            matched_entities.append(ent)

    matched_ids = [e["id"] for e in matched_entities]

    # Fetch 1-2 hop investigative relationships around matched entities (or full financial/secret edges if general)
    if matched_ids:
        rel_rows = db.execute_logged(
            """
            MATCH (a)-[r]-(b)
            WHERE a.id IN $ids
              AND NOT b:Document AND NOT b:Claim
              AND NOT type(r) IN ['MENTIONS', 'ASSERTS', 'ABOUT']
            OPTIONAL MATCH (d:Document {id: r.doc_id})
            RETURN startNode(r).id AS s_id, startNode(r).name AS s_name,
                   type(r) AS rel_type,
                   endNode(r).id AS t_id, endNode(r).name AS t_name,
                   coalesce(r.evidence_quote, r.quote, '') AS quote,
                   r.amount AS amount, r.date AS date,
                   d.id AS doc_id, d.title AS doc_title
            LIMIT 30
            """,
            {"ids": matched_ids},
            purpose="Retrieve investigative subgraph around mentioned entities",
            log=log,
        )
    else:
        rel_rows = db.execute_logged(
            """
            MATCH (a)-[r]->(b)
            WHERE NOT a:Document AND NOT b:Document AND NOT a:Claim AND NOT b:Claim
            OPTIONAL MATCH (d:Document {id: r.doc_id})
            RETURN a.id AS s_id, a.name AS s_name,
                   type(r) AS rel_type,
                   b.id AS t_id, b.name AS t_name,
                   coalesce(r.evidence_quote, r.quote, '') AS quote,
                   r.amount AS amount, r.date AS date,
                   d.id AS doc_id, d.title AS doc_title
            LIMIT 35
            """,
            purpose="Retrieve core investigative relationship graph",
            log=log,
        )

    # If 2+ entities matched, also run Relate multi-hop path query between first two!
    path_result = None
    if len(matched_ids) >= 2:
        path_res = db.find_hidden_link(matched_ids[0], matched_ids[1])
        log.extend(path_res.cypher_log)
        if path_res.found:
            path_result = path_res.model_dump(exclude={"cypher_log"})

    # Always pull claims & contradictions from Relate
    claims = db.execute_logged(
        """
        MATCH (d:Document)-[:ASSERTS]->(c:Claim)
        OPTIONAL MATCH (c)-[:ABOUT]->(e)
        RETURN c.id AS id, c.statement AS statement, d.id AS doc_id, d.title AS doc_title,
               collect(DISTINCT e.id) AS about_ids, collect(DISTINCT e.name) AS about_names
        """,
        purpose="Retrieve claims and document provenance",
        log=log,
    )
    contradictions = db.execute_logged(
        """
        MATCH (c1:Claim)-[r:CONTRADICTS]->(c2:Claim)
        OPTIONAL MATCH (d1:Document)-[:ASSERTS]->(c1)
        OPTIONAL MATCH (d2:Document)-[:ASSERTS]->(c2)
        RETURN c1.id AS c1_id, c1.statement AS c1_stmt, d1.id AS d1_id, d1.title AS d1_title,
               c2.id AS c2_id, c2.statement AS c2_stmt, d2.id AS d2_id, d2.title AS d2_title,
               r.reason AS reason
        """,
        purpose="Retrieve flagged contradictions across documents",
        log=log,
    )

    docs = db.execute_logged(
        "MATCH (d:Document) RETURN d.id AS id, d.title AS title, d.date AS date",
        purpose="Load document index for citations",
        log=log,
    )

    return {
        "matched_entities": matched_entities,
        "relationships": rel_rows,
        "path": path_result,
        "claims": claims,
        "contradictions": contradictions,
        "docs": {d["id"]: d for d in docs if d.get("id")},
    }


def _fallback_answer(question: str, ctx: dict[str, Any], log: list[CypherLogEntry]) -> AskResponse:
    """Deterministic, high-signal graph Q&A fallback when GEMINI_API_KEY is not configured."""
    q_lower = question.lower()
    docs_map = ctx["docs"]
    citations_by_id: dict[str, Citation] = {}
    highlights: list[str] = []

    def add_citation(doc_id: str | None, quote: str | None = None) -> None:
        if doc_id and doc_id in docs_map and doc_id not in citations_by_id:
            citations_by_id[doc_id] = Citation(
                doc_id=doc_id,
                doc_title=str(docs_map[doc_id]["title"]),
                quote=quote,
            )

    parts: list[str] = []

    # 1. Contradiction / Lie / Alibi focus
    if any(w in q_lower for w in ("contradict", "lie", "alibi", "conflict", "red flag", "chicago", "whereabout")):
        contras = ctx["contradictions"]
        if contras:
            parts.append(f"**Found {len(contras)} direct contradiction(s) in the Relate graph:**")
            for c in contras:
                parts.append(
                    f"- **{c['reason']}**\n"
                    f"  - *{c.get('d1_title')}*: \"{c['c1_stmt']}\"\n"
                    f"  - *{c.get('d2_title')}*: \"{c['c2_stmt']}\""
                )
                add_citation(c.get("d1_id"), c.get("c1_stmt"))
                add_citation(c.get("d2_id"), c.get("c2_stmt"))
                highlights.extend([x for x in (c.get("c1_id"), c.get("c2_id"), c.get("d1_id"), c.get("d2_id")) if x])
        else:
            parts.append(
                "**No contradictions are currently flagged in the case graph.** "
                "Try clicking **Drop Leaked Memo** to ingest new evidence and check if official statements hold up."
            )

    # 2. Multi-hop path if 2 entities were mentioned
    path = ctx.get("path")
    if path and path.get("found"):
        parts.append(f"**Multi-hop trail ({path['hops']} hops):** {path['summary']}")
        for step in path.get("steps", []):
            amt = f" ({step['amount']})" if step.get("amount") else ""
            doc_ref = f" [{step['doc_title']}]" if step.get("doc_title") else ""
            parts.append(f"- {step['source_name']} —`{step['rel_type']}`{amt}→ {step['target_name']}{doc_ref}")
            add_citation(step.get("doc_id"), step.get("quote"))
        highlights.extend(path.get("node_ids", []))

    # 3. Money / financial trail focus
    if any(w in q_lower for w in ("money", "financial", "paid", "wire", "transfer", "kickback", "follow", "dollar", "$")):
        money_rels = [
            r for r in ctx["relationships"]
            if r.get("rel_type") in ("PAID", "TRANSFERRED_TO", "SUBCONTRACTED_TO", "AWARDED_TO", "CONTRACTED_WITH", "LOBBIED_FOR", "CONTROLS")
            or r.get("amount")
        ]
        if money_rels:
            parts.append("**Financial & control links traced in Relate:**")
            seen_rel = set()
            for r in money_rels:
                key = (r["s_id"], r["rel_type"], r["t_id"])
                if key in seen_rel:
                    continue
                seen_rel.add(key)
                amt = f" **{r['amount']}**" if r.get("amount") else ""
                doc_ref = f" [{r['doc_title']}]" if r.get("doc_title") else ""
                parts.append(f"- **{r['s_name']}** —`{r['rel_type']}`{amt}→ **{r['t_name']}**{doc_ref}")
                add_citation(r.get("doc_id"), r.get("quote"))
                highlights.extend([r["s_id"], r["t_id"]])

    # 4. General entity summary if nothing specific triggered yet
    if not parts:
        matched = ctx["matched_entities"]
        rels = ctx["relationships"]
        if matched:
            names = ", ".join(f"**{e['name']}** ({e['label']})" for e in matched[:4])
            parts.append(f"**Graph context for {names}:**")
            highlights.extend([e["id"] for e in matched])
        else:
            parts.append("**Case overview from the Relate graph:**")

        seen_rel = set()
        for r in rels[:8]:
            key = (r["s_id"], r["rel_type"], r["t_id"])
            if key in seen_rel:
                continue
            seen_rel.add(key)
            amt = f" ({r['amount']})" if r.get("amount") else ""
            doc_ref = f" [{r['doc_title']}]" if r.get("doc_title") else ""
            parts.append(f"- {r['s_name']} —`{r['rel_type']}`{amt}→ {r['t_name']}{doc_ref}")
            add_citation(r.get("doc_id"), r.get("quote"))
            highlights.extend([r["s_id"], r["t_id"]])

        if ctx["contradictions"]:
            parts.append(f"\n⚠️ **Active Red Flags:** {len(ctx['contradictions'])} contradiction(s) detected across documents.")

    return AskResponse(
        answer="\n".join(parts),
        citations=list(citations_by_id.values()),
        highlight_node_ids=list(dict.fromkeys(highlights)),
        mode="graph_fallback",
        cypher_log=log,
    )


def answer_case_question(db: RedStringDB, question: str) -> AskResponse:
    """Answer a natural-language question using Relate graph context + Gemini (with deterministic fallback)."""
    log: list[CypherLogEntry] = []
    ctx = _retrieve_graph_context(db, question, log)

    if is_gemini_configured():
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", "").strip())
            model_name = get_gemini_model()

            prompt = f"""You are RedString, an investigative research analyst answering questions strictly from a Relate graph database.

USER QUESTION: {question}

GRAPH CONTEXT FROM RELATE:
{json.dumps({k: v for k, v in ctx.items() if k != "docs"}, indent=2)}

INSTRUCTIONS:
1. Answer clearly and concisely using ONLY the facts in GRAPH CONTEXT.
2. Highlight multi-hop connections, dollar amounts, dates, and contradictions when relevant.
3. Cite document titles inline like [Document Title] and return their `doc_id`s in `cited_doc_ids`.
4. Return the exact node `id`s most relevant to your answer in `highlight_node_ids` so the UI highlights them on the corkboard.
"""
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=_GeminiQASchema,
                    temperature=0.2,
                ),
            )
            parsed: _GeminiQASchema = (
                resp.parsed  # type: ignore[assignment]
                if resp.parsed is not None
                else _GeminiQASchema.model_validate_json(resp.text or "{}")
            )
            citations = [
                Citation(
                    doc_id=did,
                    doc_title=str(ctx["docs"][did]["title"]),
                )
                for did in parsed.cited_doc_ids
                if did in ctx["docs"]
            ]
            return AskResponse(
                answer=parsed.answer,
                citations=citations,
                highlight_node_ids=list(dict.fromkeys(parsed.highlight_node_ids)),
                mode="gemini",
                cypher_log=log,
            )
        except Exception as exc:
            print(f"[RedString] Gemini Q&A failed ({exc}); using Relate graph fallback.")

    return _fallback_answer(question, ctx, log)
