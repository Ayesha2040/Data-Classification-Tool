import { useState, useEffect, useCallback } from 'react';
import { API } from './config';
import Upload from './tabs/Upload';
import Datasets from './tabs/Datasets';
import DocScan from './tabs/DocScan';
import DocDetail from './tabs/DocDetail';
import ExecSummary from './tabs/ExecSummary';

const TABS = ["Upload", "Datasets", "Document scan", "Document detail", "Executive summary"];

const DEFAULT_FRAMEWORKS = {
  dde: { id: "dde", label: "DDE", full: "Dubai Data Manual", tiers: {
    open: { label: "Open", bg: "#EAF3DE", fg: "#27500A" },
    conf: { label: "Shared — confidential", bg: "#FAEEDA", fg: "#633806" },
    sens: { label: "Shared — sensitive", bg: "#FCEBEB", fg: "#791F1F" },
    secret: { label: "Shared — secret", bg: "#EEEDFE", fg: "#3C3489" },
  }},
  uaef: { id: "uaef", label: "UAE Federal", full: "TDRA Digital Data Framework", tiers: {
    open: { label: "Open", bg: "#EAF3DE", fg: "#27500A" },
    conf: { label: "Confidential", bg: "#FAEEDA", fg: "#633806" },
    sens: { label: "Sensitive", bg: "#FCEBEB", fg: "#791F1F" },
    secret: { label: "Secret", bg: "#EEEDFE", fg: "#3C3489" },
  }},
};

export default function App() {
  const [tab, setTab] = useState(0);
  const [fw, setFw] = useState("dde");
  const [frameworks, setFrameworks] = useState(DEFAULT_FRAMEWORKS);
  const [scannedDocs, setScannedDocs] = useState([]);
  const [selectedIdx, setSelectedIdx] = useState(null);
  const [scanning, setScanning] = useState(false);

  // Fetch framework definitions from backend
  useEffect(() => {
    fetch(`${API}/frameworks`)
      .then(r => r.json())
      .then(data => {
        if (data && Object.keys(data).length > 0) setFrameworks(data);
      })
      .catch(() => {}); // Fall back to defaults
  }, []);

  const handleScanResults = useCallback((results) => {
    const valid = results.filter(r => !r.error);
    setScannedDocs(prev => [...prev, ...valid]);
    if (valid.length > 0) setTab(2); // Jump to scan results
  }, []);

  const handleSelectDoc = (idx) => { setSelectedIdx(idx); setTab(3); };
  const handleBack = () => setTab(2);

  return (
    <div style={{ fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif", color: "#2C2C2A", maxWidth: 960, margin: "0 auto", padding: "0 16px" }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "16px 0 12px", flexWrap: "wrap", gap: 8 }}>
        <div>
          <div style={{ fontSize: 20, fontWeight: 500 }}>EY data classification tool</div>
          <div style={{ fontSize: 13, color: "#888" }}>Data discovery & governance</div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <span style={{ background: "#EAF3DE", color: "#27500A", padding: "3px 10px", borderRadius: 20, fontSize: 11, fontWeight: 500 }}>
            {scannedDocs.length} file{scannedDocs.length !== 1 ? 's' : ''} scanned
          </span>
          <span style={{ background: "#F5F4F0", color: "#5F5E5A", padding: "3px 10px", borderRadius: 20, fontSize: 11, fontWeight: 500 }}>
            EY AI & Data Analytics
          </span>
        </div>
      </div>

      {/* Tab navigation */}
      <div style={{ display: "flex", gap: 0, borderBottom: "0.5px solid #e5e4e0", marginBottom: 24 }}>
        {TABS.map((t, i) => (
          <div key={t} onClick={() => setTab(i)} style={{
            padding: "10px 18px", fontSize: 13, cursor: "pointer",
            color: tab === i ? "#2C2C2A" : "#5F5E5A",
            fontWeight: tab === i ? 500 : 400,
            borderBottom: tab === i ? "2px solid #2C2C2A" : "2px solid transparent",
          }}>{t}</div>
        ))}
      </div>

      {/* Tab content */}
      {tab === 0 && <Upload onResults={handleScanResults} scanning={scanning} setScanning={setScanning} frameworks={frameworks} fw={fw} />}
      {tab === 1 && <Datasets fw={fw} setFw={setFw} frameworks={frameworks} scannedDocs={scannedDocs} />}
      {tab === 2 && <DocScan fw={fw} setFw={setFw} frameworks={frameworks} docs={scannedDocs} onSelectDoc={handleSelectDoc} />}
      {tab === 3 && <DocDetail fw={fw} setFw={setFw} frameworks={frameworks} doc={scannedDocs[selectedIdx]} onBack={handleBack} />}
      {tab === 4 && <ExecSummary fw={fw} setFw={setFw} frameworks={frameworks} docs={scannedDocs} />}
    </div>
  );
}
