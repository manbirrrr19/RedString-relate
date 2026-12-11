"""Seed script and fixtures for 'The Harborview Transit Contract' investigation."""

from __future__ import annotations

from pathlib import Path

from .db import RedStringDB
from .models import (
    DocumentExtractionResult,
    ExtractedClaim,
    ExtractedContradiction,
    ExtractedEntity,
    ExtractedRelationship,
)

CASE_NAME = "The Harborview Transit Contract"

INITIAL_DOCUMENTS: list[dict] = [
    {
        "doc_id": "doc_council_minutes",
        "title": "City Council Procurement Minutes (Feb 14, 2026)",
        "date": "2026-02-14",
        "source_type": "Official Minutes",
        "text": (
            "On February 14, 2026, Deputy Mayor Marcus Vance chaired the emergency procurement session "
            "for the $42M Harborview Light Rail Expansion. Despite CivicTrack Engineering submitting a "
            "competing bid $8.4M lower, the committee voted 4-2 to award the $42M contract to Apex Rail Systems. "
            "During public questioning, Deputy Mayor Marcus Vance stated on the record that he had zero prior "
            "contact with any Apex Rail executives or consultants before the February 14 vote. Vance also "
            "waived the standard 30-day subcontracting disclosure review, citing urgent federal grant deadlines."
        ),
        "extraction": DocumentExtractionResult(
            entities=[
                ExtractedEntity(
                    id="person_marcus_vance",
                    label="Person",
                    name="Marcus Vance",
                    role="Deputy Mayor of Infrastructure",
                    mention_quote="Deputy Mayor Marcus Vance chaired the emergency procurement session",
                ),
                ExtractedEntity(
                    id="event_light_rail_award",
                    label="Event",
                    name="Harborview Light Rail Contract Vote",
                    date="2026-02-14",
                    location="Harborview City Hall",
                    mention_quote="voted 4-2 to award the $42M contract to Apex Rail Systems",
                ),
                ExtractedEntity(
                    id="org_apex_rail",
                    label="Organization",
                    name="Apex Rail Systems",
                    org_type="Transit Contractor",
                    jurisdiction="Delaware",
                    mention_quote="award the $42M contract to Apex Rail Systems",
                ),
                ExtractedEntity(
                    id="org_civictrack",
                    label="Organization",
                    name="CivicTrack Engineering",
                    org_type="Competing Bidder",
                    jurisdiction="California",
                    mention_quote="CivicTrack Engineering submitting a competing bid $8.4M lower",
                ),
            ],
            relationships=[
                ExtractedRelationship(
                    source_name="Marcus Vance",
                    target_name="Harborview Light Rail Contract Vote",
                    rel_type="CHAIRED",
                    evidence_quote="Deputy Mayor Marcus Vance chaired the emergency procurement session for the $42M Harborview Light Rail Expansion.",
                    date="2026-02-14",
                ),
                ExtractedRelationship(
                    source_name="Harborview Light Rail Contract Vote",
                    target_name="Apex Rail Systems",
                    rel_type="AWARDED_TO",
                    evidence_quote="the committee voted 4-2 to award the $42M contract to Apex Rail Systems.",
                    date="2026-02-14",
                    amount="$42,000,000",
                ),
                ExtractedRelationship(
                    source_name="CivicTrack Engineering",
                    target_name="Harborview Light Rail Contract Vote",
                    rel_type="BID_ON",
                    evidence_quote="CivicTrack Engineering submitting a competing bid $8.4M lower",
                    date="2026-02-14",
                ),
            ],
            claims=[
                ExtractedClaim(
                    id="claim_no_conflict",
                    statement="Deputy Mayor Marcus Vance had zero prior contact with any Apex Rail executives or consultants before February 14, 2026.",
                    about_names=["Marcus Vance", "Apex Rail Systems"],
                    evidence_quote="Deputy Mayor Marcus Vance stated on the record that he had zero prior contact with any Apex Rail executives or consultants before the February 14 vote.",
                    date_claimed="2026-02-14",
                    confidence="high",
                ),
                ExtractedClaim(
                    id="claim_fast_track",
                    statement="Marcus Vance waived the 30-day subcontracting disclosure review solely due to federal grant deadlines.",
                    about_names=["Marcus Vance", "Harborview Light Rail Contract Vote"],
                    evidence_quote="Vance also waived the standard 30-day subcontracting disclosure review, citing urgent federal grant deadlines.",
                    date_claimed="2026-02-14",
                    confidence="medium",
                ),
            ],
        ),
    },
    {
        "doc_id": "doc_bid_filing",
        "title": "Harborview Transit Authority Contract Filing #HT-2026-09",
        "date": "2026-02-20",
        "source_type": "Public Filing",
        "text": (
            "Contract #HT-2026-09 between Harborview Transit Authority and Apex Rail Systems was executed on "
            "February 20, 2026, signed by Apex Rail CEO Victor Chen. Schedule C lists a $9.2M signaling-software "
            "subcontract awarded to Bluewater Holdings Ltd., registered in the Cayman Islands, with no disclosed "
            "beneficial owners. Apex Rail Systems certified in Section 9 that Bluewater Holdings Ltd. is an "
            "independent overseas engineering vendor with no ties to city officials."
        ),
        "extraction": DocumentExtractionResult(
            entities=[
                ExtractedEntity(
                    id="org_harborview_transit",
                    label="Organization",
                    name="Harborview Transit Authority",
                    org_type="Municipal Agency",
                    jurisdiction="City of Harborview",
                    mention_quote="Contract #HT-2026-09 between Harborview Transit Authority and Apex Rail Systems",
                ),
                ExtractedEntity(
                    id="org_apex_rail",
                    label="Organization",
                    name="Apex Rail Systems",
                    org_type="Transit Contractor",
                    jurisdiction="Delaware",
                    mention_quote="signed by Apex Rail CEO Victor Chen",
                ),
                ExtractedEntity(
                    id="person_victor_chen",
                    label="Person",
                    name="Victor Chen",
                    role="CEO, Apex Rail Systems",
                    mention_quote="signed by Apex Rail CEO Victor Chen",
                ),
                ExtractedEntity(
                    id="org_bluewater_holdings",
                    label="Organization",
                    name="Bluewater Holdings Ltd.",
                    org_type="Offshore Shell / Subcontractor",
                    jurisdiction="Cayman Islands",
                    mention_quote="a $9.2M signaling-software subcontract awarded to Bluewater Holdings Ltd., registered in the Cayman Islands",
                ),
            ],
            relationships=[
                ExtractedRelationship(
                    source_name="Harborview Transit Authority",
                    target_name="Apex Rail Systems",
                    rel_type="CONTRACTED_WITH",
                    evidence_quote="Contract #HT-2026-09 between Harborview Transit Authority and Apex Rail Systems was executed on February 20, 2026.",
                    date="2026-02-20",
                    amount="$42,000,000",
                ),
                ExtractedRelationship(
                    source_name="Victor Chen",
                    target_name="Apex Rail Systems",
                    rel_type="LEADS",
                    evidence_quote="signed by Apex Rail CEO Victor Chen.",
                    date="2026-02-20",
                ),
                ExtractedRelationship(
                    source_name="Apex Rail Systems",
                    target_name="Bluewater Holdings Ltd.",
                    rel_type="SUBCONTRACTED_TO",
                    evidence_quote="Schedule C lists a $9.2M signaling-software subcontract awarded to Bluewater Holdings Ltd., registered in the Cayman Islands.",
                    date="2026-02-20",
                    amount="$9,200,000",
                ),
            ],
            claims=[
                ExtractedClaim(
                    id="claim_independent_sub",
                    statement="Bluewater Holdings Ltd. is an independent overseas engineering vendor with no ties to Harborview city officials.",
                    about_names=["Bluewater Holdings Ltd.", "Apex Rail Systems"],
                    evidence_quote="Apex Rail Systems certified in Section 9 that Bluewater Holdings Ltd. is an independent overseas engineering vendor with no ties to city officials.",
                    date_claimed="2026-02-20",
                    confidence="medium",
                ),
            ],
        ),
    },
    {
        "doc_id": "doc_lobby_disclosure",
        "title": "Municipal Lobbying Disclosure Q1 2026",
        "date": "2026-03-02",
        "source_type": "Regulatory Filing",
        "text": (
            "Q1 2026 lobbying registry confirms principal lobbyist Elena Rostova, Managing Partner of "
            "Meridian Advisory LLC (Delaware), was retained by Apex Rail Systems for $180,000 to advise on "
            "municipal transit procurement. Disclosure logs record two formal meetings between Elena Rostova "
            "and Transit Board Commissioner Daniel Ortiz in January 2026. No meetings with the Deputy Mayor's "
            "office were disclosed."
        ),
        "extraction": DocumentExtractionResult(
            entities=[
                ExtractedEntity(
                    id="person_elena_rostova",
                    label="Person",
                    name="Elena Rostova",
                    role="Principal Lobbyist & Consultant",
                    mention_quote="principal lobbyist Elena Rostova, Managing Partner of Meridian Advisory LLC",
                ),
                ExtractedEntity(
                    id="org_meridian_advisory",
                    label="Organization",
                    name="Meridian Advisory LLC",
                    org_type="Consulting & Lobbying Firm",
                    jurisdiction="Delaware",
                    mention_quote="Managing Partner of Meridian Advisory LLC (Delaware)",
                ),
                ExtractedEntity(
                    id="org_apex_rail",
                    label="Organization",
                    name="Apex Rail Systems",
                    org_type="Transit Contractor",
                    mention_quote="retained by Apex Rail Systems for $180,000",
                ),
                ExtractedEntity(
                    id="person_daniel_ortiz",
                    label="Person",
                    name="Daniel Ortiz",
                    role="Transit Board Commissioner",
                    mention_quote="two formal meetings between Elena Rostova and Transit Board Commissioner Daniel Ortiz",
                ),
                ExtractedEntity(
                    id="org_harborview_transit",
                    label="Organization",
                    name="Harborview Transit Authority",
                    org_type="Municipal Agency",
                    mention_quote="Transit Board Commissioner Daniel Ortiz",
                ),
            ],
            relationships=[
                ExtractedRelationship(
                    source_name="Elena Rostova",
                    target_name="Meridian Advisory LLC",
                    rel_type="MANAGES",
                    evidence_quote="principal lobbyist Elena Rostova, Managing Partner of Meridian Advisory LLC (Delaware)",
                    date="2026-03-02",
                ),
                ExtractedRelationship(
                    source_name="Elena Rostova",
                    target_name="Apex Rail Systems",
                    rel_type="LOBBIED_FOR",
                    evidence_quote="Elena Rostova ... was retained by Apex Rail Systems for $180,000 to advise on municipal transit procurement.",
                    date="2026-01-10",
                    amount="$180,000",
                ),
                ExtractedRelationship(
                    source_name="Elena Rostova",
                    target_name="Daniel Ortiz",
                    rel_type="MET_WITH",
                    evidence_quote="Disclosure logs record two formal meetings between Elena Rostova and Transit Board Commissioner Daniel Ortiz in January 2026.",
                    date="2026-01-22",
                ),
                ExtractedRelationship(
                    source_name="Daniel Ortiz",
                    target_name="Harborview Transit Authority",
                    rel_type="SERVES_ON",
                    evidence_quote="Transit Board Commissioner Daniel Ortiz",
                ),
            ],
            claims=[],
        ),
    },
    {
        "doc_id": "doc_press_release",
        "title": "Mayor's Office Press Release & Bid Protest Notice",
        "date": "2026-03-08",
        "source_type": "Press Release",
        "text": (
            "Mayor Claire Holloway defended the Harborview Light Rail Contract Vote as transparent and fully "
            "audited after CivicTrack Engineering filed a formal bid protest with the Harborview Inspector General. "
            "Addressing rumors of back-channel meetings, the Mayor's Office released a travel log stating that "
            "Deputy Mayor Marcus Vance was in Chicago attending a municipal finance summit on February 9, 2026."
        ),
        "extraction": DocumentExtractionResult(
            entities=[
                ExtractedEntity(
                    id="person_claire_holloway",
                    label="Person",
                    name="Claire Holloway",
                    role="Mayor of Harborview",
                    mention_quote="Mayor Claire Holloway defended the Harborview Light Rail Contract Vote",
                ),
                ExtractedEntity(
                    id="org_inspector_general",
                    label="Organization",
                    name="Harborview Inspector General",
                    org_type="Oversight Office",
                    jurisdiction="City of Harborview",
                    mention_quote="filed a formal bid protest with the Harborview Inspector General",
                ),
                ExtractedEntity(
                    id="person_marcus_vance",
                    label="Person",
                    name="Marcus Vance",
                    role="Deputy Mayor of Infrastructure",
                    mention_quote="Deputy Mayor Marcus Vance was in Chicago attending a municipal finance summit on February 9, 2026",
                ),
                ExtractedEntity(
                    id="org_civictrack",
                    label="Organization",
                    name="CivicTrack Engineering",
                    org_type="Competing Bidder",
                    mention_quote="CivicTrack Engineering filed a formal bid protest",
                ),
                ExtractedEntity(
                    id="event_light_rail_award",
                    label="Event",
                    name="Harborview Light Rail Contract Vote",
                    mention_quote="defended the Harborview Light Rail Contract Vote",
                ),
            ],
            relationships=[
                ExtractedRelationship(
                    source_name="Claire Holloway",
                    target_name="Marcus Vance",
                    rel_type="SUPERVISES",
                    evidence_quote="the Mayor's Office released a travel log stating that Deputy Mayor Marcus Vance was in Chicago",
                    date="2026-03-08",
                ),
                ExtractedRelationship(
                    source_name="CivicTrack Engineering",
                    target_name="Harborview Inspector General",
                    rel_type="FILED_PROTEST_WITH",
                    evidence_quote="CivicTrack Engineering filed a formal bid protest with the Harborview Inspector General.",
                    date="2026-03-08",
                ),
            ],
            claims=[
                ExtractedClaim(
                    id="claim_vance_travel",
                    statement="Deputy Mayor Marcus Vance was in Chicago attending a municipal finance summit on February 9, 2026.",
                    about_names=["Marcus Vance"],
                    evidence_quote="the Mayor's Office released a travel log stating that Deputy Mayor Marcus Vance was in Chicago attending a municipal finance summit on February 9, 2026.",
                    date_claimed="2026-03-08",
                    confidence="high",
                ),
            ],
        ),
    },
    {
        "doc_id": "doc_port_audit",
        "title": "Port & Banking Compliance Suspicious Activity Note",
        "date": "2026-03-19",
        "source_type": "Financial Audit",
        "text": (
            "Cross-border wire monitoring flagged an unusual $1.4M transfer on February 18, 2026—four days after "
            "the Harborview Light Rail vote—from Cayman-registered Bluewater Holdings Ltd. to Delaware consulting "
            "firm Meridian Advisory LLC. Compliance analysts noted the transfer was labeled 'infrastructure "
            "origination fee' despite Meridian having no engineering staff."
        ),
        "extraction": DocumentExtractionResult(
            entities=[
                ExtractedEntity(
                    id="org_bluewater_holdings",
                    label="Organization",
                    name="Bluewater Holdings Ltd.",
                    org_type="Offshore Shell / Subcontractor",
                    jurisdiction="Cayman Islands",
                    mention_quote="from Cayman-registered Bluewater Holdings Ltd. to Delaware consulting firm Meridian Advisory LLC",
                ),
                ExtractedEntity(
                    id="org_meridian_advisory",
                    label="Organization",
                    name="Meridian Advisory LLC",
                    org_type="Consulting & Lobbying Firm",
                    jurisdiction="Delaware",
                    mention_quote="to Delaware consulting firm Meridian Advisory LLC",
                ),
            ],
            relationships=[
                ExtractedRelationship(
                    source_name="Bluewater Holdings Ltd.",
                    target_name="Meridian Advisory LLC",
                    rel_type="TRANSFERRED_TO",
                    evidence_quote="flagged an unusual $1.4M transfer on February 18, 2026 from Cayman-registered Bluewater Holdings Ltd. to Delaware consulting firm Meridian Advisory LLC.",
                    date="2026-02-18",
                    amount="$1,400,000",
                ),
            ],
            claims=[
                ExtractedClaim(
                    id="claim_origination_fee",
                    statement="Bluewater Holdings Ltd. wired $1.4M to Meridian Advisory LLC four days after the vote labeled as an 'infrastructure origination fee'.",
                    about_names=["Bluewater Holdings Ltd.", "Meridian Advisory LLC"],
                    evidence_quote="an unusual $1.4M transfer on February 18, 2026—four days after the Harborview Light Rail vote—from Cayman-registered Bluewater Holdings Ltd. to Delaware consulting firm Meridian Advisory LLC.",
                    date_claimed="2026-03-19",
                    confidence="high",
                ),
            ],
        ),
    },
]

LEAKED_MEMO_DOCUMENT: dict = {
    "doc_id": "doc_leaked_memo",
    "title": "LEAKED: Harborview Marina Hotel & Whistleblower Memo",
    "date": "2026-03-25",
    "source_type": "Leaked Whistleblower Memo",
    "text": (
        "CONFIDENTIAL WHISTLEBLOWER SUBMISSION TO INSPECTOR GENERAL (MARCH 25, 2026): "
        "Keycard access logs and valet receipts from the Harborview Marina Hotel prove Deputy Mayor Marcus Vance "
        "was NOT in Chicago on February 9, 2026. At 8:15 PM on February 9, Marcus Vance entered Suite 804 for a "
        "private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova—five days before the $42M rail vote. "
        "Furthermore, internal bank ledger screenshots show that on February 24, 2026, Meridian Advisory LLC wired "
        "$350,000 labeled 'real estate advisory' directly to Vance Family Trust, a private trust controlled by "
        "Marcus Vance. Bluewater Holdings' Cayman funds were routed through Meridian straight into Vance's trust."
    ),
    "extraction": DocumentExtractionResult(
        entities=[
            ExtractedEntity(
                id="person_marcus_vance",
                label="Person",
                name="Marcus Vance",
                role="Deputy Mayor of Infrastructure",
                mention_quote="Deputy Mayor Marcus Vance entered Suite 804 for a private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova",
            ),
            ExtractedEntity(
                id="person_victor_chen",
                label="Person",
                name="Victor Chen",
                role="CEO, Apex Rail Systems",
                mention_quote="private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova",
            ),
            ExtractedEntity(
                id="person_elena_rostova",
                label="Person",
                name="Elena Rostova",
                role="Principal Lobbyist & Consultant",
                mention_quote="private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova",
            ),
            ExtractedEntity(
                id="event_marina_dinner",
                label="Event",
                name="Harborview Marina Private Dinner (Suite 804)",
                date="2026-02-09",
                location="Harborview Marina Hotel",
                mention_quote="At 8:15 PM on February 9, Marcus Vance entered Suite 804 for a private dinner",
            ),
            ExtractedEntity(
                id="org_meridian_advisory",
                label="Organization",
                name="Meridian Advisory LLC",
                org_type="Consulting & Lobbying Firm",
                mention_quote="Meridian Advisory LLC wired $350,000 labeled 'real estate advisory' directly to Vance Family Trust",
            ),
            ExtractedEntity(
                id="org_vance_trust",
                label="Organization",
                name="Vance Family Trust",
                org_type="Private Family Trust",
                jurisdiction="Nevada",
                mention_quote="Vance Family Trust, a private trust controlled by Marcus Vance",
            ),
        ],
        relationships=[
            ExtractedRelationship(
                source_name="Marcus Vance",
                target_name="Elena Rostova",
                rel_type="SECRETLY_MET",
                evidence_quote="At 8:15 PM on February 9, Marcus Vance entered Suite 804 for a private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova.",
                date="2026-02-09",
            ),
            ExtractedRelationship(
                source_name="Marcus Vance",
                target_name="Victor Chen",
                rel_type="SECRETLY_MET",
                evidence_quote="Marcus Vance entered Suite 804 for a private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova—five days before the $42M rail vote.",
                date="2026-02-09",
            ),
            ExtractedRelationship(
                source_name="Marcus Vance",
                target_name="Harborview Marina Private Dinner (Suite 804)",
                rel_type="ATTENDED",
                evidence_quote="Keycard access logs and valet receipts prove Marcus Vance entered Suite 804 on February 9, 2026.",
                date="2026-02-09",
            ),
            ExtractedRelationship(
                source_name="Victor Chen",
                target_name="Harborview Marina Private Dinner (Suite 804)",
                rel_type="ATTENDED",
                evidence_quote="private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova",
                date="2026-02-09",
            ),
            ExtractedRelationship(
                source_name="Elena Rostova",
                target_name="Harborview Marina Private Dinner (Suite 804)",
                rel_type="ATTENDED",
                evidence_quote="private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova",
                date="2026-02-09",
            ),
            ExtractedRelationship(
                source_name="Meridian Advisory LLC",
                target_name="Vance Family Trust",
                rel_type="PAID",
                evidence_quote="on February 24, 2026, Meridian Advisory LLC wired $350,000 labeled 'real estate advisory' directly to Vance Family Trust.",
                date="2026-02-24",
                amount="$350,000",
            ),
            ExtractedRelationship(
                source_name="Marcus Vance",
                target_name="Vance Family Trust",
                rel_type="CONTROLS",
                evidence_quote="Vance Family Trust, a private trust controlled by Marcus Vance.",
                date="2026-02-24",
            ),
        ],
        claims=[
            ExtractedClaim(
                id="claim_marina_meeting",
                statement="Keycard logs confirm Marcus Vance was at the Harborview Marina Hotel in Harborview meeting Victor Chen and Elena Rostova on February 9, 2026.",
                about_names=["Marcus Vance", "Victor Chen", "Elena Rostova", "Harborview Marina Private Dinner (Suite 804)"],
                evidence_quote="Keycard access logs and valet receipts from the Harborview Marina Hotel prove Deputy Mayor Marcus Vance was NOT in Chicago on February 9, 2026. At 8:15 PM on February 9, Marcus Vance entered Suite 804 for a private dinner with Apex Rail CEO Victor Chen and lobbyist Elena Rostova.",
                date_claimed="2026-03-25",
                confidence="high",
            ),
            ExtractedClaim(
                id="claim_kickback_wire",
                statement="Meridian Advisory LLC wired $350,000 to Marcus Vance's private family trust ten days after the rail contract vote.",
                about_names=["Meridian Advisory LLC", "Vance Family Trust", "Marcus Vance"],
                evidence_quote="on February 24, 2026, Meridian Advisory LLC wired $350,000 labeled 'real estate advisory' directly to Vance Family Trust, a private trust controlled by Marcus Vance.",
                date_claimed="2026-03-25",
                confidence="high",
            ),
        ],
        contradictions=[
            ExtractedContradiction(
                new_claim_statement="Keycard logs confirm Marcus Vance was at the Harborview Marina Hotel in Harborview meeting Victor Chen and Elena Rostova on February 9, 2026.",
                existing_claim_id="claim_vance_travel",
                reason="Timeline Conflict: Mayor's Office travel log places Marcus Vance in Chicago on Feb 9, 2026, while hotel keycard logs place him in Suite 804 at Harborview Marina Hotel that same evening.",
            ),
            ExtractedContradiction(
                new_claim_statement="Keycard logs confirm Marcus Vance was at the Harborview Marina Hotel in Harborview meeting Victor Chen and Elena Rostova on February 9, 2026.",
                existing_claim_id="claim_no_conflict",
                reason="Testimony Conflict: Marcus Vance testified on Feb 14 that he had zero prior contact with Apex Rail executives or consultants, contradicting the Feb 9 private dinner with CEO Victor Chen and lobbyist Elena Rostova.",
            ),
        ],
    ),
}


def seed_database(db_path: Path, include_leaked_memo: bool = False) -> RedStringDB:
    """Create a fresh Relate `.rl` database populated with the Harborview Transit Contract case."""
    db_path = Path(db_path)
    if db_path.exists():
        db_path.unlink()
    # Clean any stale sidecar files if present
    for suffix in (".wal", ".lock", "-wal", "-shm"):
        sidecar = Path(str(db_path) + suffix)
        if sidecar.exists():
            sidecar.unlink()

    db = RedStringDB(db_path, case_name=CASE_NAME)
    for doc in INITIAL_DOCUMENTS:
        db.upsert_document_extraction(
            doc_id=doc["doc_id"],
            title=doc["title"],
            date=doc["date"],
            source_type=doc["source_type"],
            text=doc["text"],
            extraction=doc["extraction"],
            mode="demo_fixture",
        )
    if include_leaked_memo:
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
    db.flush()
    return db


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[2]
    target = project_root / "data" / "harborview_case.rl"
    seeded = seed_database(target, include_leaked_memo=False)
    graph = seeded.get_full_graph()
    print(
        f"Seeded {target} with {graph.stats.total_nodes} nodes and {graph.stats.total_edges} edges "
        f"({graph.stats.by_label})"
    )
    seeded.close()
