"""
EY Data Classification Tool — API Server
"""
import io
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from pipeline import scan
from frameworks import FRAMEWORKS
from export import export_xlsx

app = FastAPI(title="EY Classification Engine", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# In-memory store for scan results (demo only)
scan_store: list = []


@app.get("/api/health")
async def health():
    return {"status": "ok", "engine": "regex+rules", "version": "1.0"}


@app.get("/api/frameworks")
async def get_frameworks():
    """Serve framework definitions so frontend is data-driven."""
    return FRAMEWORKS


@app.post("/api/scan")
async def scan_file(file: UploadFile = File(...)):
    """Scan a single file."""
    content = await file.read()
    result = scan(file.filename or "unknown", content)
    if "error" not in result:
        scan_store.append(result)
    return result


@app.post("/api/scan-batch")
async def scan_batch(files: list[UploadFile] = File(...)):
    """Scan multiple files."""
    results = []
    for f in files:
        content = await f.read()
        result = scan(f.filename or "unknown", content)
        if "error" not in result:
            scan_store.append(result)
        results.append(result)
    return results


@app.get("/api/export")
async def export_report(framework: str = "dde"):
    """Export scan results as XLSX report."""
    if not scan_store:
        return {"error": "No scan results to export. Scan files first."}
    xlsx_bytes = export_xlsx(scan_store, framework)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=EY_Classification_Report.xlsx"},
    )


@app.delete("/api/results")
async def clear_results():
    """Clear stored scan results."""
    scan_store.clear()
    return {"status": "cleared"}
