import { useState } from 'react';
import { Pill, SrcIcon, Card, MetricCard, FwToggle } from '../components';

// Sample datasets — used only when no files uploaded. Classifications reflect
// what the LLM would produce: trade licence = private entity data (conf),
// revenue = entity financial (conf), contact names = personal data (sens).
const SAMPLE_DATASETS = [
  {
    id: "hr", name: "HR_Employee_Master", source: "Oracle Fusion", sourceTag: "OR", sourceColor: "#993C1D",
    desc: "Core employee records — demographics, compensation, org structure",
    rows: "2,847", tier: "sens",
    aiNote: "Classified by AI based on column semantics and UAE PDPL Art. 1. Emirates IDs and salaries linked to named employees trigger sensitive personal data classification.",
    columns: [
      { name: "EMPLOYEE_ID",  dtype: "VARCHAR", tier: "sens",  reason: "Emirates ID — personal identifier", sample: "784-19XX-XXXXXXX-X" },
      { name: "FULL_NAME",    dtype: "VARCHAR", tier: "sens",  reason: "PDPL Art. 1 — personal name",       sample: "A████ Al-M██████" },
      { name: "EMAIL",        dtype: "VARCHAR", tier: "conf",  reason: "Personal contact data",             sample: "a.████@company.ae" },
      { name: "SALARY_BASIC", dtype: "NUMBER",  tier: "sens",  reason: "Financial PII — compensation",      sample: "AED XX,XXX" },
      { name: "BANK_IBAN",    dtype: "VARCHAR", tier: "sens",  reason: "Financial account — PII",           sample: "AE## XXXX XXXX ████" },
      { name: "DEPARTMENT",   dtype: "VARCHAR", tier: "open",  reason: "Organisational metadata",           sample: "Operations" },
      { name: "JOB_TITLE",    dtype: "VARCHAR", tier: "open",  reason: "Employment metadata",               sample: "Senior Manager" },
      { name: "HIRE_DATE",    dtype: "DATE",    tier: "conf",  reason: "Employment record",                 sample: "20XX-XX-XX" },
    ],
    fwNote: {
      dde: "Contains bulk personal identifiers (Emirates ID × 2,847) linked to financial data. Classified Shared — sensitive. Requires explicit DDE approval before any data exchange.",
      pdpl: "Sensitive personal data under PDPL Art. 1. Contains identifiers linked to natural persons. DPIA required under Art. 21.",
    },
  },
  {
    id: "crm", name: "CRM_Customer_Accounts", source: "Salesforce", sourceTag: "SF", sourceColor: "#0F6E56",
    desc: "Customer relationship records — contacts, trade licences, revenue data",
    rows: "14,200", tier: "conf",
    aiNote: "Classified by AI based on column semantics and UAE PDPL Art. 1. Trade licence and revenue are private entity data (DDE Shared-confidential), not personal data. Contact names are personal data (PDPL Art. 1).",
    columns: [
      { name: "ACCOUNT_NAME",    dtype: "VARCHAR", tier: "open",  reason: "Public entity name",            sample: "Acme Trading LLC" },
      { name: "TRADE_LICENCE",   dtype: "VARCHAR", tier: "conf",  reason: "Private entity data",            sample: "DED-XXXXXX" },
      { name: "CONTACT_NAME",    dtype: "VARCHAR", tier: "sens",  reason: "PDPL Art. 1 — personal name",   sample: "M████ K████" },
      { name: "ANNUAL_REVENUE",  dtype: "NUMBER",  tier: "conf",  reason: "Entity financial data",          sample: "AED X,XXX,XXX" },
      { name: "INDUSTRY",        dtype: "VARCHAR", tier: "open",  reason: "Public classification",          sample: "Construction" },
    ],
    fwNote: {
      dde: "Contains private entity data (trade licence, revenue) and personal contact names. Classified Shared — confidential. Contact name column requires PDPL Art. 1 protections.",
      pdpl: "Personal data per PDPL Art. 1 (contact names). Private entity data outside PDPL scope but protected as business-confidential.",
    },
  },
  {
    id: "fin", name: "Vendor_Payment_Ledger", source: "Oracle Fusion", sourceTag: "OR", sourceColor: "#993C1D",
    desc: "Accounts payable — vendor payments, IBANs, invoice amounts",
    rows: "420", tier: "conf",
    aiNote: "Classified by AI. IBAN data elevates classification — financial identifiers require heightened protection even for entity accounts. Vendor names alone are business identifiers.",
    columns: [
      { name: "VENDOR_NAME",     dtype: "VARCHAR", tier: "open",  reason: "Public entity name",             sample: "Al Futtaim Group" },
      { name: "IBAN",            dtype: "VARCHAR", tier: "sens",  reason: "Financial account — PII",        sample: "AE## XXXX XXXX ████" },
      { name: "PAYMENT_AMOUNT",  dtype: "NUMBER",  tier: "conf",  reason: "Entity financial data",          sample: "AED XXX,XXX" },
    ],
    fwNote: {
      dde: "IBAN column elevates dataset to Shared — confidential. Financial payment data requires heightened protection.",
      pdpl: "IBAN constitutes financial personal data when linked to identifiable persons. Requires lawful basis under PDPL Art. 5.",
    },
  },
  {
    id: "lic", name: "Trade_Licence_Registry", source: "Salesforce", sourceTag: "SF", sourceColor: "#0F6E56",
    desc: "Public registry extract — active trade licences in Dubai",
    rows: "3,100", tier: "open",
    aiNote: "Classified by AI as non-personal. All columns are public registry data — company names, licence numbers, activity codes. No personal data present.",
    columns: [
      { name: "LICENCE_NUMBER", dtype: "VARCHAR", tier: "open", reason: "Public entity identifier", sample: "DED-123456" },
      { name: "COMPANY_NAME",   dtype: "VARCHAR", tier: "open", reason: "Public entity name",       sample: "Dubai Tech Solutions" },
      { name: "ACTIVITY",       dtype: "VARCHAR", tier: "open", reason: "Public classification",    sample: "IT Consulting" },
      { name: "STATUS",         dtype: "VARCHAR", tier: "open", reason: "Metadata status",          sample: "Active" },
    ],
    fwNote: {
      dde: "Public registry data. 'Think open' — suitable for publication on Dubai Pulse.",
      pdpl: "Non-personal data. Public business identifiers only. No PDPL obligations.",
    },
  },
];

export default function Datasets({ fw, setFw, frameworks, scannedDocs }) {
  const [expanded, setExpanded] = useState(null);

  // Build dynamic datasets from uploaded structured files.
  // Backend runs LLM at scan time and sets column.tier + column.reason.
  // No regex-based inference on the frontend — we trust what backend returns.
  const uploadedStructured = scannedDocs
    .filter(d => d.columns && d.rows)
    .map(d => ({
      id: d.id,
      name: d.name.replace(/\.[^.]+$/, ''),
      source: d.source,
      sourceTag: d.sourceTag,
      sourceColor: d.sourceColor,
      desc: `Uploaded ${d.docType?.toLowerCase() || 'file'} — ${d.rows} rows`,
      rows: d.rows,
      tier: d.tier,
      aiNote: d.llmAssessment?.summary || null,
      aiClassified: d.llmAssessment?.source === 'llm',
      columns: d.columns.map(c => ({
        name: c.name,
        dtype: c.dtype,
        tier: c.tier || "open",
        reason: c.reason || c.det || "—",
        sample: c.sample || (c.samples && c.samples[0]) || "—",
      })),
      fwNote: d.fwNote,
    }));

  const allDatasets = [...uploadedStructured, ...SAMPLE_DATASETS];
  const sensCount = allDatasets.filter(d => d.tier === "sens" || d.tier === "secret").length;
  const confCount = allDatasets.filter(d => d.tier === "conf").length;

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16, flexWrap: "wrap", gap: 8 }}>
        <div style={{ fontSize: 18, fontWeight: 500, color: "#2C2C2A" }}>Structured datasets — Client</div>
        <FwToggle fw={fw} setFw={setFw} frameworks={frameworks} />
      </div>
      <div style={{ display: "flex", gap: 12, marginBottom: 24, flexWrap: "wrap" }}>
        <MetricCard label="Datasets" value={allDatasets.length} sub={`${uploadedStructured.length} uploaded + ${SAMPLE_DATASETS.length} existing`} />
        <MetricCard label="Sensitive" value={sensCount} accent="#A32D2D" />
        <MetricCard label="Confidential" value={confCount} accent="#BA7517" />
      </div>

      {allDatasets.map(ds => (
        <Card key={ds.id} style={{ marginBottom: 12, cursor: "pointer" }}>
          <div onClick={() => setExpanded(expanded === ds.id ? null : ds.id)} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <SrcIcon tag={ds.sourceTag} color={ds.sourceColor} />
              <div>
                <div style={{ fontSize: 14, fontWeight: 500, color: "#2C2C2A" }}>{ds.name}</div>
                <div style={{ fontSize: 12, color: "#888" }}>{ds.source} · {ds.rows} rows</div>
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span style={{
                fontSize: 10, padding: "2px 8px", borderRadius: 8, fontWeight: 500,
                background: "#EEEDFE", color: "#3C3489",
                display: "inline-flex", alignItems: "center", gap: 4,
              }}>
                <svg width="10" height="10" viewBox="0 0 16 16" fill="none" stroke="#3C3489" strokeWidth="2">
                  <circle cx="8" cy="8" r="6"/><path d="M8 5v3.5l2.5 1.5"/>
                </svg>
                AI classified
              </span>
              <Pill tier={ds.tier} fw={fw} frameworks={frameworks} />
              <span style={{ fontSize: 14, color: "#888", transform: expanded === ds.id ? "rotate(90deg)" : "none", transition: "transform 0.15s" }}>›</span>
            </div>
          </div>

          {expanded === ds.id && (
            <div style={{ marginTop: 16, borderTop: "0.5px solid #e5e4e0", paddingTop: 16 }}>
              <div style={{ fontSize: 13, color: "#5F5E5A", marginBottom: 14 }}>{ds.desc}</div>

              {ds.aiNote && (
                <div style={{
                  background: "#F1EFE8",
                  borderRadius: 8,
                  padding: "10px 12px",
                  marginBottom: 14,
                  display: "flex",
                  gap: 10,
                  alignItems: "flex-start",
                }}>
                  <svg style={{ width: 16, height: 16, flexShrink: 0, marginTop: 1 }} viewBox="0 0 16 16" fill="none" stroke="#3C3489" strokeWidth="1.5">
                    <circle cx="8" cy="8" r="6"/><path d="M8 5v3.5l2.5 1.5"/>
                  </svg>
                  <div style={{ fontSize: 12, color: "#2C2C2A", lineHeight: 1.5 }}>{ds.aiNote}</div>
                </div>
              )}

              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                  <thead>
                    <tr>{["Column", "Type", "Classification", "Reasoning", "Sample"].map(h => (
                      <th key={h} style={{ textAlign: "left", padding: 8, fontWeight: 500, fontSize: 11, color: "#5F5E5A", borderBottom: "0.5px solid #e5e4e0", textTransform: "uppercase", letterSpacing: 0.4 }}>{h}</th>
                    ))}</tr>
                  </thead>
                  <tbody>{ds.columns.map((c, i) => (
                    <tr key={i}>
                      <td style={{ padding: 8, fontWeight: 500, borderBottom: "0.5px solid #e5e4e0" }}>{c.name}</td>
                      <td style={{ padding: 8, color: "#888", borderBottom: "0.5px solid #e5e4e0" }}>{c.dtype}</td>
                      <td style={{ padding: 8, borderBottom: "0.5px solid #e5e4e0" }}><Pill tier={c.tier} fw={fw} frameworks={frameworks} /></td>
                      <td style={{ padding: 8, borderBottom: "0.5px solid #e5e4e0" }}>
                        <span style={{
                          display: "inline-flex", alignItems: "center", fontSize: 11,
                          padding: "2px 8px", borderRadius: 10,
                          background: "#F1EFE8", color: "#5F5E5A",
                        }}>{c.reason}</span>
                      </td>
                      <td style={{ padding: 8, fontFamily: "monospace", fontSize: 11, color: "#888", borderBottom: "0.5px solid #e5e4e0" }}>{c.sample}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>

              {ds.fwNote && (
                <div style={{ background: "#F5F4F0", borderRadius: 8, padding: "12px 14px", fontSize: 13, color: "#5F5E5A", lineHeight: 1.6, marginTop: 16 }}>
                  <span style={{ fontWeight: 500, color: "#2C2C2A" }}>{frameworks[fw]?.full || fw}:</span> {ds.fwNote[fw]}
                </div>
              )}
            </div>
          )}
        </Card>
      ))}
    </div>
  );
}
