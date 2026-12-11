"""Document entity, relationship, claim, and contradiction extraction (Gemini + Demo Fallback)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from .models import (
    DocumentExtractionResult,
    ExtractedClaim,
    ExtractedEntity,
    ExtractedRelationship,
)


def is_gemini_configured() -> bool:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(key)


def get_gemini_model() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"


def extract_with_gemini(
    title: str,
    text: str,
    existing_context: dict[str, Any],
) -> DocumentExtractionResult:
    """Call Google Gemini 2.5 Flash with structured JSON output grounded in existing graph entities & claims."""
    from google import genai
    from google.genai import types

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    client = genai.Client(api_key=api_key)
    model_name = get_gemini_model()

    existing_entities_json = json.dumps(existing_context.get("entities", []), indent=2)
    existing_claims_json = json.dumps(existing_context.get("claims", []), indent=2)

    prompt = f"""You are an investigative analyst building a knowledge graph in Relate (Neo4j).
Analyze the new document below and extract structured entities, relationships, factual claims, and any contradictions with existing claims.

RULES:
1. Deduplicate aggressively: If an entity matches one in EXISTING_ENTITIES (even via partial name or alias), reuse its exact `id` and `name`.
2. Entity labels must be strictly one of: "Person", "Organization", "Event".
3. Every relationship MUST have a concise UPPER_SNAKE_CASE `rel_type` (e.g. PAID, TRANSFERRED_TO, CONTROLS, SECRETLY_MET, MET_WITH, WORKS_FOR, LEADS, MANAGES, LOBBIED_FOR, SUBCONTRACTED_TO, AWARDED_TO, ATTENDED, FILED_PROTEST_WITH) and a verbatim `evidence_quote` from the document.
4. Extract 1-4 high-value factual `claims` with verbatim `evidence_quote` and the entity names they are `about_names`.
5. Compare your extracted claims carefully against EXISTING_CLAIMS. If any new claim directly contradicts an existing claim (timeline conflict, alibi conflict, denied contact, undisclosed financial tie), emit an entry in `contradictions` referencing the exact `existing_claim_id` and `new_claim_statement`.

EXISTING_ENTITIES:
{existing_entities_json}

EXISTING_CLAIMS:
{existing_claims_json}

NEW DOCUMENT TITLE: {title}
NEW DOCUMENT TEXT:
{text}
"""

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DocumentExtractionResult,
            temperature=0.1,
        ),
    )

    if response.parsed is not None:
        return response.parsed  # type: ignore[return-value]
    return DocumentExtractionResult.model_validate_json(response.text or "{}")


def extract_with_heuristic(
    title: str,
    text: str,
    existing_context: dict[str, Any],
) -> DocumentExtractionResult:
    """Deterministic zero-API-key fallback extractor so judges can paste custom text without a key."""
    entities: list[ExtractedEntity] = []
    matched_names: list[str] = []
    seen_lower: set[str] = set()

    # 1. Match known entities already in the Relate graph
    for ent in existing_context.get("entities", []):
        name = str(ent.get("name", ""))
        if not name:
            continue
        pattern = re.compile(re.escape(name), re.IGNORECASE)
        m = pattern.search(text)
        if m:
            start = max(0, m.start() - 50)
            end = min(len(text), m.end() + 70)
            quote = text[start:end].strip()
            entities.append(
                ExtractedEntity(
                    id=str(ent["id"]),
                    label=ent["label"] if ent.get("label") in ("Person", "Organization", "Event") else "Organization",
                    name=name,
                    mention_quote=quote,
                )
            )
            matched_names.append(name)
            seen_lower.add(name.lower())

    # 2. Extract newly mentioned Proper-Noun phrases (2-4 capitalized words)
    org_hints = ("LLC", "Ltd", "Inc", "Corp", "Holdings", "Trust", "Authority", "Group", "Partners", "Bank", "Systems", "Advisory", "Committee")
    stop_starts = {"On", "In", "At", "The", "This", "That", "However", "Furthermore", "According", "During", "Despite", "Confidential", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"}
    for match in re.finditer(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-zA-Z.&]+){1,3})\b", text):
        cand = match.group(1).strip().rstrip(".,;:")
        first_word = cand.split()[0]
        if first_word in stop_starts or cand.lower() in seen_lower or len(cand) < 4:
            continue
        is_org = any(h.lower() in cand.lower() for h in org_hints)
        lbl = "Organization" if is_org else "Person"
        start = max(0, match.start() - 40)
        end = min(len(text), match.end() + 60)
        entities.append(
            ExtractedEntity(
                label=lbl,
                name=cand,
                mention_quote=text[start:end].strip(),
            )
        )
        matched_names.append(cand)
        seen_lower.add(cand.lower())
        if len(entities) >= 8:
            break

    # 3. Extract sentence-level relationships between co-occurring entities
    relationships: list[ExtractedRelationship] = []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if len(s.strip()) > 20]
    amount_re = re.compile(r"\$[\d,.]+(?:\s*[MBK]| million| billion)?", re.IGNORECASE)

    for sent in sentences:
        sent_ents = [n for n in matched_names if re.search(re.escape(n), sent, re.IGNORECASE)]
        if len(sent_ents) >= 2:
            low = sent.lower()
            if any(w in low for w in ("wired", "transferred", "wire")):
                rtype = "TRANSFERRED_TO"
            elif any(w in low for w in ("paid", "payment", "retainer", "kickback")):
                rtype = "PAID"
            elif any(w in low for w in ("secretly", "private dinner", "privately met")):
                rtype = "SECRETLY_MET"
            elif any(w in low for w in ("met", "meeting", "dinner")):
                rtype = "MET_WITH"
            elif any(w in low for w in ("controls", "controlled by", "owns", "beneficial")):
                rtype = "CONTROLS"
            elif any(w in low for w in ("subcontract", "vendor")):
                rtype = "SUBCONTRACTED_TO"
            elif any(w in low for w in ("lobbied", "lobbyist")):
                rtype = "LOBBIED_FOR"
            else:
                rtype = "CONNECTED_TO"
            amt_m = amount_re.search(sent)
            relationships.append(
                ExtractedRelationship(
                    source_name=sent_ents[0],
                    target_name=sent_ents[1],
                    rel_type=rtype,
                    evidence_quote=sent[:240],
                    amount=amt_m.group(0) if amt_m else None,
                )
            )

    # 4. Extract top 1-2 substantive sentences as Claims
    claims: list[ExtractedClaim] = []
    for sent in sentences[:2]:
        about = [n for n in matched_names if re.search(re.escape(n), sent, re.IGNORECASE)]
        claims.append(
            ExtractedClaim(
                statement=sent[:220],
                about_names=about,
                evidence_quote=sent[:280],
                confidence="medium",
            )
        )

    return DocumentExtractionResult(
        entities=entities,
        relationships=relationships,
        claims=claims,
        contradictions=[],
    )


def extract_document(
    title: str,
    text: str,
    existing_context: dict[str, Any],
) -> tuple[DocumentExtractionResult, str]:
    """Run Gemini extraction if configured; gracefully fall back to heuristic extraction."""
    if is_gemini_configured():
        try:
            result = extract_with_gemini(title=title, text=text, existing_context=existing_context)
            return result, "gemini"
        except Exception as exc:
            # Keep the app resilient even if an API key is invalid or rate-limited
            print(f"[RedString] Gemini extraction failed ({exc}); falling back to heuristic extractor.")
    return extract_with_heuristic(title=title, text=text, existing_context=existing_context), "heuristic"
