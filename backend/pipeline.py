"""
Pipeline orchestrator: chains extraction → detection → classification → mapping.
Single entry point: scan(filename, content) → result dict.
"""
import hashlib
from pathlib import Path

from extractors import EXTRACTORS
from detectors import detect_patterns, detect_keywords, detect_columns
from engine import classify_doc_type, build_signals, calc_confidence, calc_breakdown, redact_preview
from frameworks import determine_tier, determine_severity, build_fw_note
from llm import classify as llm_classify, build_metadata as llm_build_metadata


def scan(filename: str, content: bytes) -> dict:
    """Full scan pipeline for a single file."""
    ext = Path(filename).suffix.lower()
    size = len(content)
    size_str = f"{size / 1024:.0f} KB" if size < 1024 * 1024 else f"{size / (1024 * 1024):.1f} MB"

    # 1. Extract text
    extractor = EXTRACTORS.get(ext)
    if not extractor:
        return {"error": f"Unsupported file type: {ext}", "name": filename}

    extraction = extractor(content)
    text = extraction.get("text", "")

    # 2. Detect entities
    if extraction.get("structured") and extraction.get("cols"):
        # For structured data: column-name matching is authoritative.
        # Do NOT run text-based regex on pandas .to_string() output —
        # number sequences in IBANs/dates/IDs create false positives
        # when parsed as free text (e.g. IBAN digits match phone patterns).
        entities = detect_columns(extraction["cols"], extraction.get("rows", 0))
    else:
        entities = detect_patterns(text)

    # 3. Detect keywords
    keywords = detect_keywords(text)

    # 4. Classify document type
    doc_type = classify_doc_type(filename, extraction, entities, keywords)

    # 5. Build signal analysis
    signals = build_signals(doc_type, entities, keywords, extraction)

    # 6. Map to tiers
    tier = determine_tier(signals)
    severity = determine_severity(signals)
    confidence = calc_confidence(entities, keywords, extraction)
    breakdown = calc_breakdown(entities, keywords)

    # 7. Build detectors list for scan table
    detected_signals = [s for s in signals if s.get("detected") and s["sev"] != "info"]
    detectors = []
    for s in detected_signals[:4]:
        if s.get("entities"):
            detectors.append(s["entities"][0].split(" × ")[0])
        else:
            detectors.append(s["name"][:20])

    # 8. Framework notes
    fw_note = build_fw_note(tier, doc_type, signals)

    # 9. Content preview
    content_preview = redact_preview(text) if not extraction.get("structured") else None

    # 10. Column metadata for structured files — enriched with per-column classification
    columns = None
    if extraction.get("structured") and extraction.get("cols"):
        from detectors import COLUMN_MATCHERS, PATTERNS
        import re as _re
        columns = []
        for ci in extraction["cols"]:
            cn = ci["name"]
            samples = ci.get("samples", [])
            col_tier = "open"
            col_det = "None"

            for label, pat in COLUMN_MATCHERS.items():
                if not pat.search(cn):
                    continue

                # Determine detector and tier based on what matched
                if label == "Emirates ID":
                    if any(_re.search(r"784", s) for s in samples):
                        col_det = "Regex · Emirates ID"
                        col_tier = "sens"
                    else:
                        col_det = "None"
                        col_tier = "conf"
                elif label == "Employee number":
                    # Check if values look like Emirates IDs despite column name
                    if any(_re.search(r"784[\-\s]?\d{4}[\-\s]?\d{7}", s) for s in samples):
                        col_det = "Regex · Emirates ID pattern"
                        col_tier = "sens"
                    else:
                        col_det = "None"
                        col_tier = "open"
                elif label == "PERSON name":
                    col_det = "NER · Person"
                    col_tier = "sens"
                elif label == "Email address":
                    col_det = "Regex · Email"
                    col_tier = "conf"
                elif label == "Salary (AED)":
                    col_det = "Keyword · Salary"
                    col_tier = "sens"
                elif label == "IBAN":
                    if any(_re.search(r"AE\d{2}", s) for s in samples):
                        col_det = "Regex · IBAN"
                        col_tier = "sens"
                    elif any(_re.search(r"[A-Z]{2}\d{2}", s) for s in samples):
                        col_det = "Regex · IBAN (intl)"
                        col_tier = "sens"
                elif label == "Phone":
                    col_det = "Regex · Phone"
                    col_tier = "conf"
                elif label == "DATE (DOB)":
                    col_det = "Regex · DOB"
                    col_tier = "sens"
                elif label == "DATE (employment)":
                    col_det = "Regex · Date"
                    col_tier = "open"
                elif label == "Department":
                    col_det = "None"
                    col_tier = "open"
                elif label == "Job title":
                    col_det = "None"
                    col_tier = "open"
                elif label == "Trade licence":
                    col_det = "Regex · Trade Licence"
                    col_tier = "conf"
                elif label == "Revenue / amount":
                    col_det = "Keyword · Financial"
                    col_tier = "conf"
                elif label == "Passport":
                    col_det = "Regex · Passport"
                    col_tier = "sens"
                elif label == "Nationality":
                    col_det = "NER · Nationality"
                    col_tier = "conf"
                elif label == "Gender":
                    col_det = "NER · Gender"
                    col_tier = "conf"
                elif label == "Address":
                    col_det = "NER · Address"
                    col_tier = "conf"
                break  # Use first match

            columns.append({
                "name": cn,
                "dtype": ci.get("dtype", ""),
                "tier": col_tier,
                "det": col_det,
                "sample": samples[0] if samples else "—",
            })

    # 11. LLM classification — overrides rule-based tier + column tiers + adds assessment
    llm_result = None
    try:
        metadata = llm_build_metadata(filename, doc_type, signals, columns, extraction)
        llm_result = llm_classify(metadata)
    except Exception as e:
        print(f"LLM classification skipped: {e}")

    if llm_result and llm_result.get("source") == "llm":
        # Override file-level tier
        if llm_result.get("tier") in ("open", "conf", "sens", "secret"):
            tier = llm_result["tier"]
            severity = determine_severity(signals)
            fw_note = build_fw_note(tier, doc_type, signals)

        # Override column-level tiers + reasoning
        col_tiers = llm_result.get("column_tiers", {})
        if columns and col_tiers:
            for col in columns:
                ct = col_tiers.get(col["name"])
                if ct:
                    # Support both old format (string) and new format (dict)
                    if isinstance(ct, dict):
                        col["tier"] = ct.get("tier", col["tier"])
                        col["reason"] = ct.get("reason", "")
                        col["det"] = ct.get("reason", col.get("det", ""))
                    else:
                        col["tier"] = ct

    return {
        "id": hashlib.md5(f"{filename}{size}".encode()).hexdigest()[:8],
        "name": filename,
        "source": "Upload",
        "sourceTag": "UP",
        "sourceColor": "#534AB7",
        "folder": "Uploaded",
        "docType": doc_type,
        "size": size_str,
        "rows": str(extraction["rows"]) if extraction.get("rows") else None,
        "tier": tier,
        "conf": confidence,
        "severity": severity,
        "detectors": detectors,
        "detBreakdown": breakdown,
        "signals": signals,
        "contentPreview": content_preview,
        "fwNote": fw_note,
        "columns": columns,
        "llmAssessment": llm_result,
    }
