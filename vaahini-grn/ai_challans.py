"""Use Case 2 - Step 3: read delivery challans / packing lists with Qwen3-VL (vision) on Bedrock."""
import json
import logging
import os
import sys
import time
from pathlib import Path

import boto3
import pymupdf as fitz  # PyMuPDF
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from shared.odoo_client import ROOT  # noqa: E402
import grn_library as gl  # noqa: E402

load_dotenv(ROOT / ".env")
EXTRACTED = HERE / "output" / "extracted"

ai_log = logging.getLogger("ai_usage_challans")
if not ai_log.handlers:
    h = logging.FileHandler(ROOT / "logs" / "ai_usage.log", encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
    ai_log.addHandler(h)
    ai_log.setLevel(logging.INFO)
    ai_log.propagate = False

_rt = None


def _runtime():
    global _rt
    if _rt is None:
        _rt = boto3.client("bedrock-runtime",
                           region_name=os.getenv("BEDROCK_REGION") or os.getenv("AWS_REGION"))
    return _rt


PROMPT = """You are reading a supplier delivery document (delivery challan or packing list) received
by VAAHINI Pvt Ltd, Bengaluru, India. Read the image(s) carefully.

Return ONLY a JSON object, with no other text, in exactly this shape:
{"document_type": "delivery challan" or "packing list" or "other",
 "challan_no": "<document number exactly as printed, or null>",
 "challan_date": "<YYYY-MM-DD or null>",
 "supplier_name": "<sender company name or null>",
 "supplier_gstin": "<GSTIN or null>",
 "po_reference": "<buyer's PO number as printed, e.g. P00015, or null>",
 "items": [{"item_code": "<code if printed, else null>", "description": "<as printed>",
            "quantity": <number>, "unit": "<as printed>"}]}

Rules:
- Dates are printed in Indian format DD-MM-YYYY; convert to YYYY-MM-DD.
- Copy numbers exactly; do not calculate or guess. Use null for anything not visible.
- List every line item in the goods table, in order.
"""


def _images(path):
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".pdf":
        doc = fitz.open(p)
        imgs = [("png", page.get_pixmap(dpi=150).tobytes("png")) for page in doc][:3]
        doc.close()
        return imgs
    return [("jpeg" if ext in (".jpg", ".jpeg") else "png", p.read_bytes())]


def _parse_json(text):
    s, e = text.find("{"), text.rfind("}")
    if s == -1 or e == -1:
        raise ValueError(f"AI did not return JSON: {text[:200]}")
    return json.loads(text[s:e + 1])


def extract_challan(entry):
    """Send one document's images to the vision model and return structured data."""
    imgs = _images(entry["file"])
    content = [{"image": {"format": f, "source": {"bytes": b}}} for f, b in imgs]
    content.append({"text": PROMPT})
    model = os.environ["BEDROCK_MODEL_ID"]
    start = time.time()
    resp = _runtime().converse(modelId=model,
                               messages=[{"role": "user", "content": content}],
                               inferenceConfig={"maxTokens": 1500, "temperature": 0})
    usage = resp.get("usage", {})
    ai_log.info("challan_extract | %s | %s | in=%s out=%s total=%s | %d ms",
                Path(entry["file"]).name, model, usage.get("inputTokens"),
                usage.get("outputTokens"), usage.get("totalTokens"), (time.time() - start) * 1000)
    text = "".join(c.get("text", "") for c in resp["output"]["message"]["content"])
    data = _parse_json(text)

    items = []
    for it in data.get("items") or []:
        try:
            qty = float(it.get("quantity"))
        except (TypeError, ValueError):
            qty = None
        items.append({"item_code": it.get("item_code"), "description": it.get("description") or "",
                      "quantity": qty, "unit": it.get("unit") or ""})
    return {
        "doc_id": entry["doc_id"], "file": Path(entry["file"]).name, "source": entry["source"],
        "from_email": entry["from_email"], "received": entry["received"], "sha256": entry["sha256"],
        "document_type": data.get("document_type"), "challan_no": data.get("challan_no"),
        "challan_date": data.get("challan_date"), "supplier_name": data.get("supplier_name"),
        "supplier_gstin": data.get("supplier_gstin"), "po_reference": data.get("po_reference"),
        "items": items, "tokens": usage.get("totalTokens", 0), "error": "",
    }


def extract_pending_challans():
    """Extract every registry entry with status 'collected'; update the registry."""
    registry = gl._load_registry()
    EXTRACTED.mkdir(parents=True, exist_ok=True)
    results = []
    for e in registry:
        if e["status"] != "collected":
            continue
        try:
            r = extract_challan(e)
            out = EXTRACTED / f"{e['doc_id'].replace(':', '_')}.json"
            out.write_text(json.dumps(r, indent=2), encoding="utf-8")
            e.update(status="extracted", extracted_file=str(out),
                     challan_no=r["challan_no"], po_reference=r["po_reference"])
        except Exception as ex:
            e.update(status="extraction_failed", error=str(ex)[:300])
            r = {"doc_id": e["doc_id"], "file": Path(e["file"]).name, "challan_no": None,
                 "po_reference": None, "supplier_name": None, "challan_date": None,
                 "items": [], "tokens": 0, "error": str(ex)[:300]}
        results.append(r)
    gl._save_registry(registry)
    return results


def check_sample_answers(results):
    """Compare AI output with what the sample challans actually say. Empty list = all correct."""
    expected = {"KIS-DC-1045": ("P00015", [50, 500]), "MPC/2026/887": ("P00020", [200, 480]),
                "PEL-DC-3321": ("P00016", [20, 65]), "CSF-DC-0912": ("P00019", [100, 800]),
                "SLT-DC-221": ("P00022", [100])}
    problems = []
    for r in results:
        if r.get("error"):
            problems.append(f"{r['file']}: extraction failed - {r['error']}")
            continue
        exp = expected.get(r["challan_no"])
        if not exp:
            problems.append(f"{r['file']}: unexpected challan number {r['challan_no']}")
            continue
        qtys = sorted(i["quantity"] for i in r["items"] if i["quantity"] is not None)
        if r["po_reference"] != exp[0]:
            problems.append(f"{r['challan_no']}: PO {r['po_reference']}, expected {exp[0]}")
        if qtys != exp[1]:
            problems.append(f"{r['challan_no']}: quantities {qtys}, expected {exp[1]}")
    return problems