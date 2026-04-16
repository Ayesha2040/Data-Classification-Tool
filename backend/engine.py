"""
Classification engine: document-type classifier, signal analysis,
confidence scoring, content redaction.
"""
import re
from detectors import has_credentials

# ═══════════════════════════════════════════
# DOCUMENT-TYPE CLASSIFIER
# ═══════════════════════════════════════════

def classify_doc_type(filename: str, extraction: dict, entities: dict, keywords: dict) -> str:
    fn = filename.lower()

    # Structured data
    if extraction.get("structured") and extraction.get("rows", 0) > 0:
        if "aml_kyc" in keywords:
            return "KYC data file"
        return "Data file"

    # KYC / compliance
    if any(k in fn for k in ["kyc", "due_diligence", "cdd", "edd", "aml"]):
        return "KYC file"
    if "aml_kyc" in keywords and len(keywords.get("aml_kyc", [])) >= 2:
        return "KYC file"

    # Policy / governance
    if any(k in fn for k in ["policy", "procedure", "guideline", "standard", "governance"]):
        return "Policy document"
    if "security_controls" in keywords and len(keywords.get("security_controls", [])) >= 3:
        return "Policy document"

    # Strategy
    if any(k in fn for k in ["strategy", "board", "strategic", "roadmap"]):
        return "Strategy document"
    if "strategic_content" in keywords and len(keywords.get("strategic_content", [])) >= 3:
        return "Strategy document"

    # Contract
    if any(k in fn for k in ["contract", "agreement", "nda", "mou", "sla"]):
        return "Contract"

    # Form / template
    if any(k in fn for k in ["template", "form", "application"]):
        return "Form template"

    # Governance
    if "governance" in keywords and len(keywords.get("governance", [])) >= 2:
        return "Governance document"

    return "Document"


# ═══════════════════════════════════════════
# SIGNAL ANALYSIS ENGINE
# 9 signals with co-occurrence + escalation
# ═══════════════════════════════════════════

def build_signals(doc_type: str, entities: dict, keywords: dict, extraction: dict) -> list:
    signals = []
    rows = extraction.get("rows") or 1
    is_policy = doc_type == "Policy document"
    is_kyc = doc_type in ("KYC file", "KYC data file")
    is_strategy = doc_type == "Strategy document"

    # Helper: check if strong personal identifiers exist
    strong_ids = {"Emirates ID", "UAE Passport", "Passport"}
    has_strong_id = bool(strong_ids & set(entities.keys()))
    has_name = "PERSON name" in entities
    has_email = "Email address" in entities

    # ── 1. LINKABLE IDENTITY ──
    if not is_policy:
        link_ents = []
        link_detected = False
        for eid in ["Emirates ID", "UAE Passport", "Passport"]:
            if eid in entities:
                link_ents.append(f"{eid} × {entities[eid]:,}")
                link_detected = True
        if has_name:
            link_ents.append(f"PERSON name × {entities['PERSON name']:,}")
            link_detected = True
        for pk in ["Email address", "UAE mobile", "UAE landline", "Phone", "Address", "Nationality"]:
            if pk in entities:
                lbl = {"Email address": "Email", "UAE mobile": "UAE mobile", "UAE landline": "UAE landline"}.get(pk, pk)
                link_ents.append(f"{lbl} × {entities[pk]:,}")
        if "Trade licence" in entities and is_kyc:
            link_ents.append(f"Trade licence × {entities['Trade licence']:,}")

        if link_detected:
            # Escalation: strong ID + bulk = critical
            if has_strong_id and rows > 10:
                sev = "critical"
            elif has_strong_id:
                sev = "critical"
            elif has_name and has_email and rows > 100:
                sev = "high"
            else:
                sev = "medium"
            signals.append({"name": "Linkable identity", "sev": sev, "detected": True, "entities": link_ents,
                "detail": f"Personal identifiers that uniquely identify {rows:,} individual{'s' if rows != 1 else ''}",
                "law": {"dde": "PDPL Art. 1 — identified directly or indirectly by linking data. DDE Shared-sensitive for bulk identifiers.",
                        "uaef": "Federal PDPL — personal data of identifiable natural persons. TDRA Sensitive for bulk PII."}})

    # ── 2. FINANCIAL DATA LINKED TO PERSONS ──
    fin_ents = []
    has_fin = False
    for fk in ["Salary (AED)", "AED monetary value", "USD monetary value"]:
        if fk in entities:
            fin_ents.append(f"{fk} × {entities[fk]:,}")
            has_fin = True
    for ik in ["IBAN (UAE)", "IBAN (international)", "Credit card", "SWIFT/BIC"]:
        if ik in entities:
            fin_ents.append(f"{ik} × {entities[ik]:,}")
            has_fin = True

    if has_fin and has_strong_id and not is_policy:
        # Co-occurrence: financial + strong ID = critical for bulk
        sev = "critical" if rows > 100 else "high"
        signals.append({"name": "Financial data linked to persons", "sev": sev, "detected": True, "entities": fin_ents,
            "detail": "Financial values directly tied to identifiable individuals",
            "law": {"dde": "DDE Shared-sensitive — financial data linked to private entities",
                    "uaef": "TDRA Sensitive — financial PII requires encryption at rest and in transit"}})
    elif has_fin and (has_name or has_email) and not is_policy:
        signals.append({"name": "Financial data linked to persons", "sev": "high", "detected": True, "entities": fin_ents,
            "detail": "Financial values linked to identifiable persons (without strong unique ID)",
            "law": {"dde": "DDE Shared-sensitive — financial data with personal linkage",
                    "uaef": "TDRA Sensitive — financial records linked to persons"}})
    elif has_fin and not is_policy:
        pe_ents = []
        if "Trade licence" in entities:
            pe_ents.append(f"Trade licence × {entities['Trade licence']:,}")
        pe_ents.extend(fin_ents)
        signals.append({"name": "Private entity data", "sev": "medium", "detected": True, "entities": pe_ents,
            "detail": "Financial data for entities (not linked to identifiable individuals)",
            "law": {"dde": "DDE Shared-confidential — private entity financial data",
                    "uaef": "Confidential — commercial financial records"}})

    # ── 3. AML/CFT REGULATED DATA ──
    aml_kws = keywords.get("aml_kyc", [])
    pep_kws = keywords.get("pep", [])
    sanc_kws = keywords.get("sanctions", [])
    sar_kws = keywords.get("suspicious_activity", [])

    aml_total = len(aml_kws) + len(pep_kws) + len(sanc_kws) + len(sar_kws)
    if aml_total >= 2 or is_kyc:
        ae = []
        if pep_kws: ae.append(f"PEP screening × {len(pep_kws)}")
        if sanc_kws: ae.append(f"Sanctions check × {len(sanc_kws)}")
        if any(k in aml_kws for k in ["source of funds", "source of wealth"]): ae.append("Source of funds declaration × 1")
        if sar_kws: ae.append(f"Suspicious activity × {len(sar_kws)}")
        if not ae: ae.append(f"AML/KYC keywords × {aml_total}")
        signals.append({"name": "AML/CFT regulated data", "sev": "critical", "detected": True, "entities": ae,
            "detail": "Contains AML/CFT regulated content requiring strict access controls",
            "law": {"dde": "Federal Decree-Law 20/2018 (AML-CFT); CBUAE Rulebook 6.4.1 (PEP); Cabinet Decision 74/2020 (sanctions)",
                    "uaef": "Federal AML/CFT law — regulated customer due diligence records"}})

    # ── 4. SENSITIVE PERSONAL DATA (PDPL Art. 1 sensitive categories) ──
    sensitive_cats = ["health_medical", "biometric", "criminal", "religious", "ethnic", "genetic", "minors"]
    sens_ents = []
    for cat in sensitive_cats:
        kws = keywords.get(cat, [])
        if kws:
            label = cat.replace("_", "/").replace("health/medical", "Health/medical")
            sens_ents.append(f"{label.title()} × {len(kws)}")
    if sens_ents:
        signals.append({"name": "Sensitive personal data", "sev": "critical", "detected": True, "entities": sens_ents,
            "detail": "Contains sensitive personal data categories under PDPL Art. 1",
            "law": {"dde": "PDPL Art. 1 — sensitive personal data (health, biometric, criminal, religious, ethnic, genetic, minors)",
                    "uaef": "Federal PDPL — sensitive personal data requiring explicit consent and enhanced protection"}})

    # ── 5. STRATEGIC / CLASSIFIED CONTENT ──
    strat_kws = keywords.get("strategic_content", [])
    sec_kws = keywords.get("security_controls", [])
    gov_kws = keywords.get("governance", [])
    legal_kws = keywords.get("legal_privilege", [])

    if is_strategy and strat_kws:
        signals.append({"name": "Strategic / classified content", "sev": "high", "detected": True,
            "entities": [f"{kw.title()} × 1" for kw in strat_kws[:6]],
            "detail": "Strategic business content — disclosure would cause significant damage",
            "law": {"dde": "DDE Shared — secret. Shareable only between named individuals under strict controls.",
                    "uaef": "Secret. Disclosure would cause significant damage to organisational interests."}})
    elif is_policy and sec_kws:
        signals.append({"name": "Strategic / classified content", "sev": "medium", "detected": True,
            "entities": [f"{kw.title()} × 1" for kw in sec_kws[:6]],
            "detail": "Internal security procedures — operational knowledge an attacker could exploit",
            "law": {"dde": "DDE Shared-confidential — internal operational procedures not for public release",
                    "uaef": "TDRA Confidential — internal government operational documentation"}})
    elif gov_kws and len(gov_kws) >= 2:
        signals.append({"name": "Strategic / classified content", "sev": "medium", "detected": True,
            "entities": [f"{kw.title()} × 1" for kw in gov_kws[:4]],
            "detail": "Governance documentation with restricted distribution",
            "law": {"dde": "DDE Shared-confidential — governance records", "uaef": "Confidential — governance documentation"}})
    elif legal_kws:
        signals.append({"name": "Strategic / classified content", "sev": "high", "detected": True,
            "entities": [f"{kw.title()} × 1" for kw in legal_kws[:4]],
            "detail": "Legally privileged content — protected from disclosure",
            "law": {"dde": "DDE Shared-sensitive — legally privileged material", "uaef": "Sensitive — legal privilege applies"}})

    # ── 6. EMPLOYMENT DATA LINKED TO PERSONS ──
    emp_ents = []
    for ek in ["Job title", "Department", "DATE (DOB)", "Gender", "Nationality"]:
        if ek in entities:
            emp_ents.append(f"{ek} × {entities[ek]:,}")
    emp_kws = keywords.get("employment", [])
    if emp_kws and not emp_ents:
        emp_ents = [f"{kw.title()} reference × 1" for kw in emp_kws[:3]]

    has_linkable = any(s["name"] == "Linkable identity" and s["detected"] for s in signals)

    if emp_ents and has_linkable and not is_policy:
        sev = "high" if rows > 100 else "low"
        signals.append({"name": "Employment data linked to persons", "sev": sev, "detected": True, "entities": emp_ents,
            "detail": "Employment records linked to named individuals",
            "law": {"dde": "PDPL Art. 1 — personal data; UAE Labour Law (Federal Decree-Law 33/2021)",
                    "uaef": "Federal PDPL — employment records of identifiable persons"}})
    elif emp_ents and not is_policy:
        signals.append({"name": "Employment data linked to persons", "sev": "low", "detected": True, "entities": emp_ents,
            "detail": "Employment context without strong personal identifiers",
            "law": {"dde": "DDE Shared-confidential — employment records", "uaef": "Confidential — routine employment records"}})

    # ── 7. PERSONAL DATA (non-linkable) ──
    if not has_linkable and not is_policy:
        pd_ents = []
        for pk in ["PERSON name", "DATE (DOB)", "Employee number", "Email address", "Gender", "Nationality", "Address"]:
            if pk in entities:
                lbl = {"Email address": "Email"}.get(pk, pk)
                pd_ents.append(f"{lbl} × {entities[pk]:,}")
        if pd_ents:
            sev = "medium" if len(pd_ents) >= 2 else "low"
            signals.append({"name": "Personal data", "sev": sev, "detected": True, "entities": pd_ents,
                "detail": "Identifiable personal data without strong unique identifiers",
                "law": {"dde": "PDPL Art. 1 — personal data definition. DDE Shared-confidential.",
                        "uaef": "Federal PDPL — identifiable personal data requiring standard protection"}})

    # ── 8. CREDENTIALS / SYSTEM ACCESS ──
    if has_credentials(entities):
        cred_ents = []
        for ck in ["API key", "Connection string", "Private key marker", "Password in config"]:
            if ck in entities:
                cred_ents.append(f"{ck} × {entities[ck]:,}")
        signals.append({"name": "Credentials / system access", "sev": "critical", "detected": True, "entities": cred_ents,
            "detail": "System credentials or access keys detected — immediate security risk",
            "law": {"dde": "DDE Shared-sensitive — system access credentials require immediate remediation",
                    "uaef": "TDRA Sensitive — credentials exposure is a security incident"}})

    # ── 9. INCIDENTAL CONTACT DETAILS (policy docs only) ──
    if is_policy:
        ic = []
        if "Email address" in entities: ic.append(f"Team email × {entities['Email address']}")
        if "UAE landline" in entities: ic.append(f"UAE landline × {entities['UAE landline']}")
        if "UAE mobile" in entities: ic.append(f"UAE mobile × {entities['UAE mobile']}")
        if ic:
            signals.append({"name": "Incidental contact details", "sev": "info", "detected": True, "entities": ic,
                "detail": "Departmental contact points — not personal data records",
                "law": {"dde": "Not classified as personal data — organisational contact, not an individual",
                        "uaef": "Not personal data under Federal PDPL — team-level contact information"}})

    # ── ALL CLEAR ──
    if not signals:
        ae = []
        if "Trade licence" in entities: ae.append(f"Trade licence (public) × {entities['Trade licence']:,}")
        if not ae: ae = ["No sensitive entities detected"]
        signals.append({"name": "All signals clear", "sev": "low", "detected": True, "entities": ae,
            "detail": "No personal, sensitive, or restricted content detected",
            "law": {"dde": "DDE Open — suitable for publication on Dubai Pulse", "uaef": "Open — no access restrictions"}})

    # ── NOT-DETECTED PLACEHOLDERS ──
    det_names = {s["name"] for s in signals}
    for n in ["Linkable identity", "Financial data linked to persons", "Sensitive personal data",
              "AML/CFT regulated data", "Employment data linked to persons", "Strategic / classified content",
              "Credentials / system access"]:
        if n not in det_names:
            signals.append({"name": n, "sev": "info", "detected": False})

    return signals


# ═══════════════════════════════════════════
# CONFIDENCE SCORER
# ═══════════════════════════════════════════

def calc_confidence(entities: dict, keywords: dict, extraction: dict) -> float:
    score = 0.5
    ec = sum(entities.values())
    if ec > 1000: score += 0.3
    elif ec > 100: score += 0.25
    elif ec > 10: score += 0.2
    elif ec > 0: score += 0.1

    kc = sum(len(v) for v in keywords.values())
    if kc > 10: score += 0.15
    elif kc > 5: score += 0.12
    elif kc > 2: score += 0.08
    elif kc > 0: score += 0.05

    if extraction.get("structured"): score += 0.05
    return min(round(score, 2), 0.99)


def calc_breakdown(entities: dict, keywords: dict) -> dict:
    from detectors import PATTERN_GROUPS
    pat = sum(entities.get(p, 0) for grp in PATTERN_GROUPS.values() for p in grp)
    kw = sum(len(v) for v in keywords.values()) * 10
    ner = sum(v for k, v in entities.items() if k in ("PERSON name", "Job title", "Department", "DATE (DOB)", "Salary (AED)", "Revenue / amount", "Gender", "Nationality", "Address", "Employee number"))
    total = max(pat + kw + ner, 1)
    p = round(pat / total * 100)
    k = round(kw / total * 100)
    return {"pattern": p, "keyword": k, "ner": max(100 - p - k, 0)}


# ═══════════════════════════════════════════
# CONTENT REDACTOR
# ═══════════════════════════════════════════

def redact_preview(text: str, max_len: int = 500) -> str:
    if not text: return None
    p = text[:max_len]
    p = re.sub(r"([a-zA-Z0-9._%+\-]{2})[a-zA-Z0-9._%+\-]+@", r"\1████@", p)
    p = re.sub(r"(\+971[\-\s]?\d)[\d\-\s]{6,}", r"\1████", p)
    p = re.sub(r"(0\d)[\d\-\s]{7,}", r"\1████", p)
    p = re.sub(r"(784[\-\s]?\d{2})\d{2}[\-\s]?\d{7}[\-\s]?\d", r"\1XX-XXXXXXX-X", p)
    p = re.sub(r"(AE\d{2}\s?\d{4})\s?\d{4}\s?\d{4}\s?\d{3}", r"\1 XXXX XXXX ████", p)
    p = re.sub(r"\b4(\d{3})[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?(\d{4})\b", r"4\1 XXXX XXXX \2", p)
    return p
