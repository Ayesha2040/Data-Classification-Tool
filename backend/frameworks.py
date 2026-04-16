"""
Framework definitions: DDE + UAE Federal TDRA.
Tier mapping logic. Framework notes generator.
Served via /api/frameworks so frontend is data-driven.
"""

FRAMEWORKS = {
    "dde": {
        "id": "dde",
        "label": "DDE",
        "full": "Dubai Data Manual",
        "authority": "Dubai Data Establishment",
        "tiers": {
            "open":   {"label": "Open",                  "bg": "#EAF3DE", "fg": "#27500A", "order": 0},
            "conf":   {"label": "Shared — confidential",  "bg": "#FAEEDA", "fg": "#633806", "order": 1},
            "sens":   {"label": "Shared — sensitive",     "bg": "#FCEBEB", "fg": "#791F1F", "order": 2},
            "secret": {"label": "Shared — secret",        "bg": "#EEEDFE", "fg": "#3C3489", "order": 3},
        },
    },
    "pdpl": {
        "id": "pdpl",
        "label": "PDPL",
        "full": "UAE PDPL — Federal Decree-Law 45/2021",
        "authority": "UAE Data Office",
        "tiers": {
            "open":   {"label": "Non-personal data",       "bg": "#EAF3DE", "fg": "#27500A", "order": 0},
            "conf":   {"label": "Personal data",           "bg": "#FAEEDA", "fg": "#633806", "order": 1},
            "sens":   {"label": "Sensitive personal data",  "bg": "#FCEBEB", "fg": "#791F1F", "order": 2},
            "secret": {"label": "Sensitive personal data",  "bg": "#FCEBEB", "fg": "#791F1F", "order": 2},
        },
    },
}


def determine_tier(signals: list) -> str:
    det = [s for s in signals if s.get("detected")]
    if not det:
        return "open"

    sevs = [s["sev"] for s in det]
    has_strat_high = any(s["name"] == "Strategic / classified content" and s["sev"] in ("high", "critical") for s in det)
    has_creds = any(s["name"] == "Credentials / system access" for s in det)

    if has_strat_high:
        return "secret"
    if has_creds:
        return "sens"
    if "critical" in sevs:
        return "sens"
    if "high" in sevs:
        return "sens"
    if "medium" in sevs:
        return "conf"
    return "open"


def determine_severity(signals: list) -> str:
    det = [s for s in signals if s.get("detected")]
    if not det:
        return "low"
    for sv in ["critical", "high", "medium", "low", "info"]:
        if any(s["sev"] == sv for s in det):
            return sv
    return "low"


def build_fw_note(tier: str, doc_type: str, signals: list) -> dict:
    notes = {}
    for fw_id, fw in FRAMEWORKS.items():
        tier_label = fw["tiers"][tier]["label"]
        if tier == "open":
            notes[fw_id] = f"No sensitive data detected. Classified {tier_label}. Suitable for public dissemination."
        elif tier == "secret":
            notes[fw_id] = f"Classified {tier_label}. Access restricted to named individuals only. Approval required before any exchange."
        elif tier == "sens":
            notes[fw_id] = f"Classified {tier_label}. Mandatory encryption at rest and in transit. Explicit approval required before exchange."
        else:
            notes[fw_id] = f"Classified {tier_label}. Shareable across authorised government entities with data-sharing agreement."

        # Add doc-type specific context
        if doc_type == "Policy document":
            notes[fw_id] += " Internal governance document — not for public release."
        elif doc_type in ("KYC file", "KYC data file"):
            notes[fw_id] += " AML/CFT regulated — access restricted to compliance function."
        elif doc_type == "Strategy document":
            notes[fw_id] += " Strategic content — named-individual access only."

    return notes
