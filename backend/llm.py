"""
LLM-driven classification and risk assessment.
Single call at scan time — classifies file tier, column tiers, and generates
summary + regulations + recommendations.
Sends ONLY metadata (signal names, column names, detector results) — never data values.
"""
import os, json, httpx

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
MODEL = "claude-sonnet-4-20250514"
API_URL = "https://api.anthropic.com/v1/messages"

SYSTEM_PROMPT = """You are a UAE data classification expert. You receive structured metadata about a scanned file — signal analysis, column names with detector results, and detection counts. You NEVER receive actual data values.

Produce a single JSON object with these fields:

1. "tier": One of "open", "conf", "sens", "secret". Based on DDE Dubai Data Manual:
   - "open" = no personal or sensitive data, suitable for public release
   - "conf" = private entity data (company financials, trade licences) OR internal data not for public release
   - "sens" = personal data (PDPL Art. 1) linked to identifiable persons, or financial accounts linked to persons
   - "secret" = strategic/classified content (board minutes, acquisitions, M&A) or credentials/system access

2. "column_tiers": Object mapping each column name to an object with "tier" and "reason". Use these rules grounded in UAE PDPL:
   - Personal data about individuals (names, Emirates ID, DOB, passport, email, phone, address, nationality, gender) = "sens" or "conf"
   - Identity documents (Emirates ID, passport, visa) = "sens"
   - Financial data linked to persons (salary, IBAN) = "sens"
   - Private entity data NOT about persons (company name, trade licence, revenue, industry) = "conf" or "open"
   - A trade licence number is a BUSINESS identifier, not personal data = "conf"
   - Company revenue is entity data, not personal data = "conf"
   - Generic fields (status, industry, activity code, department, job title) = "open"
   Only include columns present in the input.
   Each column entry: {"tier": "conf", "reason": "Private entity data"} — reason should be 2-4 words explaining the semantic category (e.g. "PDPL Art. 1 — personal data", "Private entity data", "Public entity name", "Financial PII").

3. "summary": 2-3 sentence plain-language summary. Reference UAE PDPL Art. 1, AML-CFT Law, CBUAE Rulebook, DDE where applicable. Be specific about what was detected and why.

4. "regulations": List of objects with "regulation", "relevance", "severity". Only include actually applicable regulations from:
   - UAE PDPL (Federal Decree-Law 45/2021)
   - AML-CFT Law (Federal Decree-Law 20/2018)
   - CBUAE Rulebook 6.4.1 (PEP)
   - DDE Dubai Data Manual
   - NESA IAS T5/T6
   - UAE Labour Law (Federal Decree-Law 33/2021)

5. "recommendations": List of 3-5 objects with "action" and "detail". Specific to UAE context.

6. "risk_score": Integer 0-100. Based on severity and volume of findings.

Respond ONLY with valid JSON. No markdown, no preamble, no backticks."""


def classify(metadata: dict) -> dict:
    """Run LLM classification on scan metadata. Returns tier, column_tiers, assessment."""
    if not API_KEY:
        return None  # Caller falls back to rule-based

    try:
        resp = httpx.post(API_URL, headers={
            "x-api-key": API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }, json={
            "model": MODEL,
            "max_tokens": 800,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": f"Classify this file:\n\n{json.dumps(metadata, indent=2)}"}],
        }, timeout=15.0)
        resp.raise_for_status()
        text = resp.json().get("content", [{}])[0].get("text", "").strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text[:-3]
        result = json.loads(text.strip())
        result["source"] = "llm"
        return result
    except Exception as e:
        print(f"LLM classification failed: {e}")
        return None


def build_metadata(filename, doc_type, signals, columns, extraction):
    """Build the metadata payload sent to LLM — no data values."""
    signals_summary = []
    for s in signals:
        if s.get("detected"):
            signals_summary.append({
                "signal": s["name"],
                "severity": s.get("sev", "medium"),
                "detail": s.get("detail", ""),
                "legal_basis": s.get("legal", ""),
            })

    col_info = []
    if columns:
        for c in columns:
            col_info.append({
                "name": c["name"],
                "dtype": c.get("dtype", ""),
                "detector": c.get("det", "None"),
                "current_tier": c.get("tier", "open"),
            })

    return {
        "file_name": filename,
        "file_type": doc_type,
        "signals_detected": signals_summary,
        "columns": col_info,
        "row_count": extraction.get("rows"),
        "is_structured": extraction.get("structured", False),
    }
