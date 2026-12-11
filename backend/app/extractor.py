"""Document entity, relationship, claim, and contradiction extraction (Gemini + Enhanced Heuristic Fallback)."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from .models import (
    DocumentExtractionResult,
    ExtractedClaim,
    ExtractedContradiction,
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

    # Cap extremely long PDFs gracefully while keeping key context
    clipped_text = text[:28000]

    prompt = f"""You are an investigative analyst building a knowledge graph in Relate (Neo4j).
Analyze the new document below and extract structured entities, relationships, factual claims, and any contradictions with existing claims.

RULES:
1. Deduplicate aggressively: If an entity matches one in EXISTING_ENTITIES (even via partial name, title, or alias), reuse its exact `id` and `name`.
2. Entity labels must be strictly one of: "Person", "Organization", "Event".
3. Every relationship MUST have a concise UPPER_SNAKE_CASE `rel_type` (e.g. PAID, TRANSFERRED_TO, CONTROLS, SECRETLY_MET, MET_WITH, WORKS_FOR, LEADS, MANAGES, LOBBIED_FOR, SUBCONTRACTED_TO, AWARDED_TO, ATTENDED, INVESTED_IN, ACQUIRED, PARTNERED_WITH, SUED, FILED_PROTEST_WITH) and a verbatim `evidence_quote` from the document.
4. Extract 1-5 high-value factual `claims` with verbatim `evidence_quote` and the entity names they are `about_names`.
5. Compare your extracted claims carefully against EXISTING_CLAIMS. If any new claim directly contradicts an existing claim (timeline conflict, alibi conflict, differing amounts, denied contact, undisclosed financial tie), emit an entry in `contradictions` referencing the exact `existing_claim_id` and `new_claim_statement`.

EXISTING_ENTITIES:
{existing_entities_json}

EXISTING_CLAIMS:
{existing_claims_json}

NEW DOCUMENT TITLE: {title}
NEW DOCUMENT TEXT:
{clipped_text}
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


_ORG_HINTS = (
    "LLC", "Ltd", "Inc", "Corp", "Corporation", "Holdings", "Trust", "Authority",
    "Group", "Partners", "Bank", "Systems", "Advisory", "Committee", "Department",
    "Ministry", "Agency", "Board", "Court", "Foundation", "Institute", "University",
    "Hospital", "Association", "Council", "Commission", "Capital", "Ventures",
    "Technologies", "Solutions", "Services", "Enterprises", "Industries", "Labs",
    "Engineering", "Office", "Bureau", "Fund", "Company", "Co.",
)

_EVENT_HINTS = (
    "Summit", "Hearing", "Conference", "Vote", "Meeting", "Dinner", "Audit",
    "Trial", "Merger", "Acquisition", "Election", "Inquiry", "Review", "Session",
    "Forum", "Symposium", "Settlement", "Investigation", "Contract Award",
)

_STOP_STARTS = {
    "On", "In", "At", "To", "By", "Of", "As", "For", "From", "With", "The",
    "This", "That", "These", "Those", "However", "Furthermore", "Moreover",
    "Therefore", "According", "During", "Despite", "Although", "Because",
    "Confidential", "Section", "Page", "Table", "Figure", "Exhibit", "Appendix",
    "Schedule", "Article", "Chapter", "Summary", "Introduction", "Conclusion",
    "Overview", "Background", "Note", "Notes", "Report", "Document", "File",
    "Date", "Subject", "Dear", "Sincerely", "Best", "Regards", "Please",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December", "Monday", "Tuesday",
    "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
}

_STOP_FULL = {
    "united states", "new york", "los angeles", "san francisco", "executive summary",
    "table of contents", "annual report", "press release", "public filing",
    "all rights reserved", "privacy policy", "terms of service",
}


def extract_with_heuristic(
    title: str,
    text: str,
    existing_context: dict[str, Any],
) -> DocumentExtractionResult:
    """Enhanced zero-API-key extractor that cross-links entities across multiple PDFs and flags basic conflicts."""
    clean_text = re.sub(r"[ \t]+", " ", text)
    entities: list[ExtractedEntity] = []
    matched_names: list[str] = []
    seen_lower: set[str] = set()

    # 1. Cross-link against known entities already in the Relate graph (exact or distinctive surname/core match)
    for ent in existing_context.get("entities", []):
        name = str(ent.get("name", "")).strip()
        if not name:
            continue
        pattern = re.compile(re.escape(name), re.IGNORECASE)
        m = pattern.search(clean_text)
        if m:
            start = max(0, m.start() - 55)
            end = min(len(clean_text), m.end() + 75)
            quote = clean_text[start:end].replace("\n", " ").strip()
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

    # 2. Discover new Organizations, Events, and People ranked by frequency in the document
    cand_counts: dict[str, int] = {}
    cand_first_pos: dict[str, tuple[int, int]] = {}
    cand_canonical: dict[str, str] = {}

    # Capture 2-4 word proper-noun phrases (allowing '&', '.', '-' inside org names)
    phrase_re = re.compile(
        r"\b([A-Z][a-zA-Z'’-]+(?:\s+(?:of|and|&|for|the)?\s*[A-Z][a-zA-Z0-9.&'’-]+){1,3})\b"
    )
    for match in phrase_re.finditer(clean_text):
        cand = re.sub(r"\s+", " ", match.group(1)).strip().rstrip(".,;:")
        words = cand.split()
        if len(words) < 2 or len(cand) < 4 or len(cand) > 64:
            continue
        if words[0] in _STOP_STARTS or words[-1] in {"Of", "And", "For", "The"}:
            continue
        low = cand.lower()
        if low in seen_lower or low in _STOP_FULL:
            continue
        # Skip ALL-CAPS section headers unless it includes a known org suffix
        if cand.isupper() and not any(h.lower() in low for h in _ORG_HINTS):
            continue
        cand_counts[low] = cand_counts.get(low, 0) + 1
        if low not in cand_first_pos:
            cand_first_pos[low] = (match.start(), match.end())
            cand_canonical[low] = cand

    ranked_cands = sorted(cand_counts.items(), key=lambda kv: (-kv[1], cand_first_pos[kv[0]][0]))

    for low, _count in ranked_cands:
        if len(entities) >= 14:
            break
        cand = cand_canonical[low]
        pos_s, pos_e = cand_first_pos[low]
        start = max(0, pos_s - 45)
        end = min(len(clean_text), pos_e + 75)
        quote = clean_text[start:end].replace("\n", " ").strip()

        if any(re.search(rf"\b{re.escape(h)}\b", cand, re.IGNORECASE) for h in _ORG_HINTS):
            lbl = "Organization"
        elif any(re.search(rf"\b{re.escape(h)}\b", cand, re.IGNORECASE) for h in _EVENT_HINTS):
            lbl = "Event"
        elif len(cand.split()) <= 3:
            lbl = "Person"
        else:
            lbl = "Organization"

        entities.append(
            ExtractedEntity(
                label=lbl,  # type: ignore[arg-type]
                name=cand,
                mention_quote=quote,
            )
        )
        matched_names.append(cand)
        seen_lower.add(low)

    # 3. Extract sentence-level relationships between co-occurring entities
    relationships: list[ExtractedRelationship] = []
    seen_rel_pairs: set[tuple[str, str, str]] = set()
    normalized_prose = re.sub(r"\s+", " ", clean_text).strip()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", normalized_prose) if len(s.strip()) > 24]
    amount_re = re.compile(r"\$[\d,.]+(?:\s*(?:[MBK]|million|billion|thousand))?", re.IGNORECASE)
    date_re = re.compile(
        r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+\d{4}\b|\b\d{4}-\d{2}-\d{2}\b"
    )

    for sent in sentences:
        sent_ents = [n for n in matched_names if re.search(re.escape(n), sent, re.IGNORECASE)]
        if len(sent_ents) < 2:
            continue
        low = sent.lower()
        if any(w in low for w in ("wired", "transferred", "wire transfer", "routed")):
            rtype = "TRANSFERRED_TO"
        elif any(w in low for w in ("paid", "payment", "retainer", "kickback", "funded", "compensated")):
            rtype = "PAID"
        elif any(w in low for w in ("secretly", "private dinner", "privately met", "undisclosed meeting")):
            rtype = "SECRETLY_MET"
        elif any(w in low for w in ("met with", "met ", "meeting", "dinner", "spoke with")):
            rtype = "MET_WITH"
        elif any(w in low for w in ("controls", "controlled by", "owns", "beneficial owner", "parent company")):
            rtype = "CONTROLS"
        elif any(w in low for w in ("subcontract", "sub-contract", "vendor")):
            rtype = "SUBCONTRACTED_TO"
        elif any(w in low for w in ("awarded", "contracted with", "signed a contract", "signed contract")):
            rtype = "CONTRACTED_WITH"
        elif any(w in low for w in ("lobbied", "lobbyist", "retained by")):
            rtype = "LOBBIED_FOR"
        elif any(w in low for w in ("invested", "investor", "backed")):
            rtype = "INVESTED_IN"
        elif any(w in low for w in ("acquired", "bought", "merged with")):
            rtype = "ACQUIRED"
        elif any(w in low for w in ("sued", "lawsuit", "protested", "filed a complaint", "charged")):
            rtype = "DISPUTED_WITH"
        elif any(w in low for w in ("ceo", "director", "partner", "president", "leads", "manages", "chaired", "works for", "employed")):
            rtype = "WORKS_FOR"
        else:
            rtype = "CONNECTED_TO"

        amt_m = amount_re.search(sent)
        date_m = date_re.search(sent)
        pair_key = (sent_ents[0].lower(), rtype, sent_ents[1].lower())
        if pair_key in seen_rel_pairs:
            continue
        seen_rel_pairs.add(pair_key)

        relationships.append(
            ExtractedRelationship(
                source_name=sent_ents[0],
                target_name=sent_ents[1],
                rel_type=rtype,
                evidence_quote=sent[:260],
                amount=amt_m.group(0) if amt_m else None,
                date=date_m.group(0) if date_m else None,
            )
        )
        if len(relationships) >= 20:
            break

    # 4. Extract up to 3 high-signal Claims (prefer sentences with numbers, dates, or named entities)
    def _claim_score(s: str) -> int:
        score = 0
        if amount_re.search(s):
            score += 3
        if date_re.search(s):
            score += 2
        if any(w in s.lower() for w in ("never", "not ", "denied", "confirmed", "stated", "alleged", "contradict", "proves", "claimed")):
            score += 2
        ent_hits = sum(1 for n in matched_names if re.search(re.escape(n), s, re.IGNORECASE))
        return score + min(ent_hits, 3)

    ranked_sents = sorted(sentences[:40], key=_claim_score, reverse=True)
    claims: list[ExtractedClaim] = []
    for sent in ranked_sents[:3]:
        if _claim_score(sent) == 0 and claims:
            break
        about = [n for n in matched_names if re.search(re.escape(n), sent, re.IGNORECASE)]
        claims.append(
            ExtractedClaim(
                statement=sent[:240],
                about_names=about[:5],
                evidence_quote=sent[:280],
                confidence="medium",
            )
        )

    # 5. Lightweight heuristic contradiction check against existing claims (negation / conflicting dollar amount on same entity)
    contradictions: list[ExtractedContradiction] = []
    neg_words = ("not ", "never ", "no prior ", "denied ", "false", "did not ", "was not ")
    existing_claims = existing_context.get("claims", [])
    for new_clm in claims:
        new_low = new_clm.statement.lower()
        new_has_neg = any(w in new_low for w in neg_words)
        new_amts = set(amount_re.findall(new_clm.statement))
        for old_clm in existing_claims:
            old_stmt = str(old_clm.get("statement") or "")
            old_id = str(old_clm.get("id") or "")
            if not old_stmt or not old_id:
                continue
            shared_ents = [n for n in new_clm.about_names if n.lower() in old_stmt.lower()]
            if not shared_ents:
                continue
            old_low = old_stmt.lower()
            old_has_neg = any(w in old_low for w in neg_words)
            old_amts = set(amount_re.findall(old_stmt))
            if new_has_neg != old_has_neg and len(shared_ents) >= 1:
                contradictions.append(
                    ExtractedContradiction(
                        new_claim_statement=new_clm.statement,
                        existing_claim_id=old_id,
                        reason=f"Potential Conflict regarding {', '.join(shared_ents[:2])}: opposing statements across documents.",
                    )
                )
                break
            if new_amts and old_amts and new_amts != old_amts and len(shared_ents) >= 2:
                contradictions.append(
                    ExtractedContradiction(
                        new_claim_statement=new_clm.statement,
                        existing_claim_id=old_id,
                        reason=f"Figure Discrepancy on {', '.join(shared_ents[:2])}: {', '.join(new_amts)} vs {', '.join(old_amts)}.",
                    )
                )
                break

    return DocumentExtractionResult(
        entities=entities,
        relationships=relationships,
        claims=claims,
        contradictions=contradictions,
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
            print(f"[RedString] Gemini extraction failed ({exc}); falling back to heuristic extractor.")
    return extract_with_heuristic(title=title, text=text, existing_context=existing_context), "heuristic"
