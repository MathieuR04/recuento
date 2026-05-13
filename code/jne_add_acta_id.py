"""
JNE Add Acta ID
===============
Reads a CSV with a "table_id" column (EG.2026XXXXXX codes), fetches each
case's RESOLUCION PDF, extracts the polling table number, and writes output.

Extraction priority:
  1. Scan ALL doc asunto fields (instant, no PDF needed) — catches PRONUNCIAMIENTO
  2. Try each RESOLUCION PDF until one yields a match (catches correction resolutions)

Install:  pip3 install requests pypdf tqdm
Run:      python3 jne_add_acta_id.py table_id.csv
Update:   python3 jne_add_acta_id.py table_id_with_acta.csv
"""

import re, csv, sys, io, time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from tqdm import tqdm

try:
    from pypdf import PdfReader
except ImportError:
    try:
        from PyPDF2 import PdfReader
    except ImportError:
        raise ImportError("Run: pip3 install pypdf")

BASE    = "https://plataformahistorico.jne.gob.pe"
WORKERS = 10
DELAY   = 0.2

# All confirmed patterns across all JEEs and formats
RE_ACTA = re.compile(
    r'(?:MESA|SUFRAGIO)\s+N[°º.]{1,2}\s*([09]\d{5})'   # MESA/SUFRAGIO N° 086808
    r'|N[ÚU]MERO\s+DE\s+MESA[:\s]+([09]\d{5})'          # NÚMERO DE MESA: 087426
    r'|ACTA\s+ELECTORAL\s+N[°º.]{1,2}\s*([09]\d{5})'     # ACTA ELECTORAL N.° 047202
    r'|\b([09]\d{5})-\d{2}-?[A-Z]\b',                    # 047202-05P suffix
    re.IGNORECASE
)

def make_session():
    s = requests.Session()
    s.headers.update({
        "User-Agent":        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "X-Requested-With":  "XMLHttpRequest",
        "Content-Type":      "application/json",
        "Referer":           BASE + "/Expediente/BusquedaExpediente",
    })
    return s

def find_acta(text):
    m = RE_ACTA.search(text)
    return next((g for g in m.groups() if g is not None), None) if m else None

def process(codigo, session):
    try:
        r = session.post(
            BASE + "/Expediente/BuscandoCodigo",
            json={"strNumExpedienteFiltro": codigo},
            timeout=30
        )
        r.raise_for_status()
        docs = (r.json().get("data") or {}).get("lReporteBusquedaExpediente") or []
    except Exception as e:
        return codigo, "", f"api_error:{e}"

    if not docs:
        return codigo, "", "no_docs"

    # Pass 1: scan ALL asunto fields — catches PRONUNCIAMIENTO with mesa in text
    for doc in docs:
        acta = find_acta(doc.get("strAsunto") or "")
        if acta:
            return codigo, acta, "ok_asunto"

    # Pass 2: try ALL RESOLUCION PDFs (not just first — some are correction resolutions)
    resols = [d for d in docs if (d.get("strTipoExpediente") or "").upper() == "RESOLUCION"]
    if not resols:
        return codigo, "", "no_resolution"

    for resol in resols:
        ruta = (resol.get("strRutaDocumento") or "").strip()
        if not ruta or not ruta.lower().endswith(".pdf"):
            continue
        try:
            time.sleep(DELAY)
            pdf_r = session.get(BASE + "/" + ruta.lstrip("/"), timeout=30)
            if pdf_r.status_code != 200:
                continue
            reader = PdfReader(io.BytesIO(pdf_r.content))
            for page in reader.pages:
                acta = find_acta(page.extract_text() or "")
                if acta:
                    return codigo, acta, "ok"
        except Exception:
            continue

    return codigo, "", "not_found_in_pdf"


def main():
    input_path  = sys.argv[1] if len(sys.argv) > 1 else "table_id.csv"
    output_path = sys.argv[2] if len(sys.argv) > 2 else input_path.replace(".csv", "_with_acta.csv")
    if input_path == output_path:
        output_path = input_path.replace(".csv", "_with_acta.csv")

    with open(input_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    code_col = fieldnames[0]
    for col in fieldnames:
        if any(str(r.get(col,"")).startswith("EG.20") for r in rows[:5]):
            code_col = col
            break

    out_fields = list(fieldnames)
    if "acta_id"     not in out_fields: out_fields.append("acta_id")
    if "acta_status" not in out_fields: out_fields.append("acta_status")

    todo = [r for r in rows if not str(r.get("acta_id","")).strip()]
    done = {r[code_col]: r for r in rows if str(r.get("acta_id","")).strip()}

    print(f"Input:   {input_path} ({len(rows)} rows, column='{code_col}')")
    print(f"Output:  {output_path}")
    print(f"Skipped: {len(done)} already have acta_id")
    print(f"To do:   {len(todo)} | Workers: {WORKERS}")

    results = dict(done)
    lock = Lock()
    found = missing = errors = 0

    def worker_fn(row):
        codigo = str(row.get(code_col) or "").strip()
        if not codigo:
            row = dict(row); row["acta_id"] = ""; row["acta_status"] = "no_code"
            return row
        _, acta, status = process(codigo, make_session())
        row = dict(row)
        row["acta_id"]     = acta
        row["acta_status"] = status
        return row

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(worker_fn, row): row for row in todo}
        with tqdm(total=len(todo), unit="case") as pbar:
            for future in as_completed(futures):
                row = future.result()
                codigo = row.get(code_col, "")
                with lock:
                    results[codigo] = row
                    if row.get("acta_id"):                      found   += 1
                    elif "error" in row.get("acta_status",""):  errors  += 1
                    else:                                       missing += 1
                pbar.update(1)
                pbar.set_postfix(found=found, missing=missing, errors=errors)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(results.get(row.get(code_col,""), row))

    print(f"\nDone: {found} found, {missing} missing, {errors} errors -> {output_path}")

if __name__ == "__main__":
    main()
