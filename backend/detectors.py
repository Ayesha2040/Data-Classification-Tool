"""
Detection layer: regex patterns, keyword dictionaries, column-name matchers.
"""
import re

# ═══════════════════════════════════════════
# REGEX PATTERNS — 20+ UAE/GCC specific
# ═══════════════════════════════════════════

PATTERNS = {
    # Personal identifiers
    "Emirates ID": re.compile(r"784[\-\s]?\d{4}[\-\s]?\d{7}[\-\s]?\d"),
    "Emirates ID (unformatted)": re.compile(r"784\d{12}"),
    "UAE Passport": re.compile(r"\b[A-Z]{1,2}\d{7,9}\b"),
    "UAE Visa Number": re.compile(r"\b\d{3}/\d{4}/\d{7}\b"),
    "UAE Unified Number": re.compile(r"\b\d{10,12}\b"),  # validated in context

    # Financial
    "IBAN (UAE)": re.compile(r"AE\d{2}\s?\d{4}\s?\d{4}\s?\d{4}\s?\d{3}"),
    "IBAN (international)": re.compile(r"(?<![A-Z])(?!AE)[A-Z]{2}\d{2}\s?[\dA-Z]{4}\s?[\dA-Z]{4}\s?[\dA-Z]{4}(?:\s?[\dA-Z]{1,4}){0,4}"),
    "Credit card (Visa)": re.compile(r"\b4\d{3}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b"),
    "Credit card (Mastercard)": re.compile(r"\b5[1-5]\d{2}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b"),
    "SWIFT/BIC": re.compile(r"\b[A-Z]{4}[A-Z]{2}\d[A-Z0-9](?:[A-Z0-9]{3})?\b"),  # Must have at least 1 digit in positions 7-8
    "AED monetary value": re.compile(r"(?:AED|Dhs?\.?)\s?[\d,]+(?:\.\d{2})?", re.I),
    "USD monetary value": re.compile(r"(?:USD|\$)\s?[\d,]+(?:\.\d{2})?", re.I),

    # Contact
    "Email address": re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"),
    "UAE mobile": re.compile(r"(?:\+971|00971)[\-\s]?(?:50|52|54|55|56|58)[\-\s]?\d{3}[\-\s]?\d{4}"),
    "UAE landline": re.compile(r"(?:\+971[\-\s]?[2-9]|0[2-9])[\-\s]?\d{3}[\-\s]?\d{4}"),
    "PO Box": re.compile(r"(?:P\.?O\.?\s*Box|PO\s*Box)\s*\d{3,6}", re.I),

    # Dates
    "DATE": re.compile(r"\b(?:\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}|\d{4}[/\-]\d{1,2}[/\-]\d{1,2})\b"),

    # Business
    "Trade licence (DED)": re.compile(r"(?:DED|DET)[\-\s]?\d{4,8}", re.I),
    "Trade licence (free zone)": re.compile(r"(?:DMCC|JAFZA|DAFZA|DIFC|DTCM|TECOM|DSO)[\-\s]?\d{4,8}", re.I),
    "TRN (Tax Registration)": re.compile(r"\b\d{15}\b"),  # UAE TRN is 15 digits

    # Credentials / system access
    "API key": re.compile(r"(?:api[_\-]?key|apikey|api[_\-]?secret)[\s:=\"']+[A-Za-z0-9\-_]{20,}", re.I),
    "Connection string": re.compile(r"(?:Server|Data Source|Host)=[^;\s]+;.*(?:Password|Pwd)=[^;\s]+", re.I),
    "Private key marker": re.compile(r"-----BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY-----"),
    "Password in config": re.compile(r"(?:password|passwd|pwd)[\s:=\"']+\S{6,}", re.I),
}

# Group patterns by signal category for scoring
PATTERN_GROUPS = {
    "personal_id": ["Emirates ID", "Emirates ID (unformatted)", "UAE Passport", "UAE Visa Number", "UAE Unified Number"],
    "financial": ["IBAN (UAE)", "IBAN (international)", "Credit card (Visa)", "Credit card (Mastercard)", "SWIFT/BIC", "AED monetary value", "USD monetary value"],
    "contact": ["Email address", "UAE mobile", "UAE landline", "PO Box"],
    "business": ["Trade licence (DED)", "Trade licence (free zone)", "TRN (Tax Registration)"],
    "credentials": ["API key", "Connection string", "Private key marker", "Password in config"],
    "dates": ["DATE"],
}


# ═══════════════════════════════════════════
# KEYWORD DICTIONARIES — 18 categories
# ═══════════════════════════════════════════

KEYWORDS = {
    # PDPL sensitive data categories (Art. 1)
    "health_medical": ["diagnosis", "treatment", "prescription", "medical record", "patient", "health condition", "disability", "blood type", "allergy", "vaccination", "hospital", "clinic", "medication", "chronic", "surgery"],
    "biometric": ["fingerprint", "retina scan", "facial recognition", "biometric", "iris scan", "voice print", "dna sample", "palm print"],
    "criminal": ["criminal record", "conviction", "arrest", "prosecution", "court order", "detention", "sentence", "parole", "probation order", "police report"],
    "religious": ["religion", "religious belief", "sect", "mosque", "church", "temple", "faith", "denomination", "prayer time"],
    "ethnic": ["ethnicity", "ethnic origin", "race", "tribal", "nationality", "national origin", "caste"],
    "genetic": ["genetic data", "genome", "dna", "hereditary", "genetic test", "gene sequence", "chromosom"],
    "minors": ["child", "minor", "juvenile", "under 18", "underage", "parental consent", "guardian", "school record", "student record"],

    # AML/KYC
    "aml_kyc": ["know your customer", "kyc", "due diligence", "cdd", "edd", "beneficial owner", "source of funds", "source of wealth", "money laundering", "aml", "terrorist financing", "cft"],
    "pep": ["pep", "politically exposed", "senior political figure", "government official", "state-owned enterprise"],
    "sanctions": ["sanctions", "screening", "watchlist", "ofac", "eu sanctions", "un sanctions", "designated person", "blacklist", "restricted party"],
    "suspicious_activity": ["suspicious activity", "sar", "str", "suspicious transaction", "unusual transaction", "fraud", "structuring"],

    # Business context
    "strategic_content": ["board resolution", "strategic plan", "revenue target", "growth strategy", "market expansion", "competitive analysis", "m&a", "acquisition target", "board approved", "not for distribution", "internal only", "budget forecast", "capex", "strategic initiative", "transformation", "confidential"],
    "employment": ["employee", "staff", "hire date", "termination", "probation", "performance review", "appraisal", "promotion", "disciplinary", "leave balance", "attendance", "training", "onboarding", "salary review"],
    "financial": ["salary", "wage", "compensation", "bonus", "allowance", "payment", "invoice", "receipt", "bank account", "debit", "credit", "transaction", "ledger", "accounts payable", "accounts receivable", "revenue", "profit", "loss"],
    "security_controls": ["incident response", "escalation", "security policy", "access control", "firewall", "intrusion detection", "vulnerability", "penetration test", "security audit", "disaster recovery", "business continuity", "encryption policy", "authentication", "authorization", "security awareness", "phishing"],
    "legal_privilege": ["legal privilege", "attorney-client", "without prejudice", "settlement", "litigation", "arbitration", "legal advice", "counsel opinion"],
    "governance": ["board minutes", "governance", "audit committee", "risk committee", "compliance report", "internal audit", "regulatory filing"],
    "customer_data": ["customer data", "client information", "subscriber", "account holder", "user data", "consumer data", "personal information"],
}


# ═══════════════════════════════════════════
# COLUMN-NAME MATCHERS (structured data)
# ═══════════════════════════════════════════

COLUMN_MATCHERS = {
    "Emirates ID": re.compile(r"(?:emirates|emirates_?id|eid_?no|national_?id|unified_?no)", re.I),
    "Employee number": re.compile(r"(?:employee_?id|emp_?id|emp_?no|staff_?id|worker_?id|employee_?number)", re.I),
    "PERSON name": re.compile(r"(?:full_?name|first_?name|last_?name|employee_?name|contact_?name|^name$|applicant|beneficiary)", re.I),
    "Email address": re.compile(r"(?:email|e_?mail)", re.I),
    "Salary (AED)": re.compile(r"(?:salary|basic_?pay|wage|compensation|allowance|gross_?pay|net_?pay|remuneration)", re.I),
    "IBAN": re.compile(r"(?:iban|bank_?account|account_?no|account_?number)", re.I),
    "Phone": re.compile(r"(?:phone|mobile|cell|contact_?number|landline|tel)", re.I),
    "DATE (DOB)": re.compile(r"(?:dob|date_?of_?birth|birth_?date)", re.I),
    "DATE (employment)": re.compile(r"(?:hire_?date|join_?date|start_?date|termination_?date|end_?date)", re.I),
    "Department": re.compile(r"(?:department|dept|division|unit|section|team)", re.I),
    "Job title": re.compile(r"(?:job_?title|position|designation|role|^title$|grade|level)", re.I),
    "Trade licence": re.compile(r"(?:trade_?licen[cs]e|licen[cs]e_?no|ded_?no|licence_?number)", re.I),
    "Revenue / amount": re.compile(r"(?:revenue|amount|payment|invoice|total|price|cost|fee|value|turnover)", re.I),
    "Passport": re.compile(r"(?:passport|travel_?doc)", re.I),
    "Nationality": re.compile(r"(?:nationality|citizenship|country_?of_?origin)", re.I),
    "Gender": re.compile(r"(?:gender|sex)", re.I),
    "Address": re.compile(r"(?:address|street|city|emirate|postal|zip|location)", re.I),
}


# ═══════════════════════════════════════════
# DETECTION FUNCTIONS
# ═══════════════════════════════════════════

def detect_patterns(text: str) -> dict:
    """Run all regex patterns against text. Returns {label: count}"""
    results = {}
    for label, pat in PATTERNS.items():
        matches = pat.findall(text)
        if matches:
            results[label] = len(matches)

    # Deduplicate: IBAN international shouldn't count UAE IBANs
    if "IBAN (international)" in results and "IBAN (UAE)" in results:
        uae_set = set(PATTERNS["IBAN (UAE)"].findall(text))
        intl = [m for m in PATTERNS["IBAN (international)"].findall(text) if m not in uae_set]
        if intl:
            results["IBAN (international)"] = len(intl)
        else:
            del results["IBAN (international)"]

    # Deduplicate: unformatted Emirates ID shouldn't double-count formatted
    if "Emirates ID (unformatted)" in results and "Emirates ID" in results:
        results["Emirates ID"] = max(results["Emirates ID"], results.pop("Emirates ID (unformatted)"))
    elif "Emirates ID (unformatted)" in results:
        results["Emirates ID"] = results.pop("Emirates ID (unformatted)")

    # Merge trade licence variants
    ded = results.pop("Trade licence (DED)", 0)
    fz = results.pop("Trade licence (free zone)", 0)
    if ded + fz > 0:
        results["Trade licence"] = ded + fz

    # Merge credit card variants
    visa = results.pop("Credit card (Visa)", 0)
    mc = results.pop("Credit card (Mastercard)", 0)
    if visa + mc > 0:
        results["Credit card"] = visa + mc

    # Merge monetary variants
    aed = results.pop("AED monetary value", 0)
    usd = results.pop("USD monetary value", 0)
    if aed > 0:
        results["AED monetary value"] = aed
    if usd > 0:
        results["USD monetary value"] = usd

    return results


def detect_keywords(text: str) -> dict:
    """Run keyword dictionaries. Returns {category: [matched_keywords]}
    Uses word boundary matching to prevent false positives.
    """
    tl = text.lower()
    results = {}
    for cat, words in KEYWORDS.items():
        matched = []
        for w in words:
            # Use word boundary for all single-word keywords
            # Multi-word phrases (with spaces) use simple containment
            if ' ' in w:
                if w in tl:
                    matched.append(w)
            else:
                if re.search(r'\b' + re.escape(w) + r'\b', tl):
                    matched.append(w)
        if matched:
            results[cat] = matched
    return results


def detect_columns(cols: list, rows: int) -> dict:
    """Detect entities from column names + sample validation. Returns {label: count}"""
    results = {}
    for ci in cols:
        cn = ci["name"]
        samples = ci.get("samples", [])
        for label, pat in COLUMN_MATCHERS.items():
            if not pat.search(cn):
                continue

            # Validate with sample data for high-confidence patterns
            if label == "Emirates ID":
                if any(re.search(r"784", s) for s in samples):
                    results[label] = results.get(label, 0) + rows
            elif label == "Employee number":
                # Check if employee ID values are actually Emirates IDs
                if any(re.search(r"784[\-\s]?\d{4}[\-\s]?\d{7}", s) for s in samples):
                    results["Emirates ID"] = results.get("Emirates ID", 0) + rows
                else:
                    results["Employee number"] = results.get("Employee number", 0) + rows
            elif label == "IBAN":
                if any(re.search(r"AE\d{2}", s) for s in samples):
                    results["IBAN (UAE)"] = results.get("IBAN (UAE)", 0) + rows
                elif any(re.search(r"[A-Z]{2}\d{2}", s) for s in samples):
                    results["IBAN (international)"] = results.get("IBAN (international)", 0) + rows
            elif label == "Salary (AED)":
                if any(re.search(r"[\d,]+", s) for s in samples):
                    results[label] = results.get(label, 0) + rows
            else:
                results[label] = results.get(label, 0) + rows
    return results


def has_credentials(entities: dict) -> bool:
    """Check if credentials/system access was detected"""
    cred_keys = {"API key", "Connection string", "Private key marker", "Password in config"}
    return bool(cred_keys & set(entities.keys()))
