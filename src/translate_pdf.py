#!/usr/bin/env python3
"""Best-effort DeepL PDF translation with original page artwork retained."""
from __future__ import annotations
import os, re, sys, time
from pathlib import Path
import fitz
import requests

ROOT = Path(__file__).resolve().parents[1]
INPUT_DIR, OUTPUT_DIR = ROOT / "input", ROOT / "output"
DEEPL_URL = os.getenv("DEEPL_API_URL") or "https://api-free.deepl.com/v2/translate"
API_KEY = os.getenv("DEEPL_API_KEY")
MAX_BATCH_BYTES = 24000
MAX_BATCH_ITEMS = 20

def translate_batch(texts):
    if not API_KEY:
        raise RuntimeError("GitHub Secret DEEPL_API_KEY ist nicht gesetzt.")
    response = requests.post(
        DEEPL_URL,
        headers={"Authorization": f"DeepL-Auth-Key {API_KEY}"},
        data=[("text", t) for t in texts] + [("target_lang", "DE"), ("preserve_formatting", "1")],
        timeout=120,
    )
    if response.status_code == 456:
        raise RuntimeError("DeepL-Kontingent aufgebraucht (HTTP 456).")
    response.raise_for_status()
    result = [x["text"] for x in response.json().get("translations", [])]
    if len(result) != len(texts):
        raise RuntimeError("DeepL lieferte eine unerwartete Anzahl Übersetzungen.")
    return result

def extract_jobs(doc):
    jobs = []
    for pno, page in enumerate(doc):
        for bno, block in enumerate(page.get_text("dict").get("blocks", [])):
            if block.get("type") != 0:
                continue
            lines = block.get("lines", [])
            spans = [s for line in lines for s in line.get("spans", []) if s.get("text", "").strip()]
            source = "\n".join("".join(s.get("text", "") for s in line.get("spans", [])) for line in lines).strip()
            if not source or not re.search(r"[A-Za-z]{2}", source):
                continue
            rect = fitz.Rect(block["bbox"])
            if rect.is_empty or rect.is_infinite:
                continue
            first = spans[0] if spans else {}
            jobs.append({
                "page": pno, "block": bno, "rect": rect, "text": source,
                "size": max(4.5, min(18.0, float(first.get("size", 9.0)))),
                "color": int(first.get("color", 0)),
                "bold": "bold" in first.get("font", "").lower() or "black" in first.get("font", "").lower(),
            })
    return jobs

def main():
    if not API_KEY:
        raise RuntimeError("DEEPL_API_KEY fehlt. Lege ihn unter Settings → Secrets and variables → Actions an.")
    INPUT_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)
    sources = sorted(INPUT_DIR.glob("*.pdf"))
    if not sources:
        raise RuntimeError("Keine PDF in input/ gefunden. Quelldatei dort hochladen und Workflow erneut starten.")
    source = sources[0]
    doc = fitz.open(source)
    print(f"Quelle: {source.name} | Seiten: {doc.page_count}")
    jobs = extract_jobs(doc)
    print(f"Textblöcke: {len(jobs)}")
    translated = []
    # DeepL limits the total request body size. Build small batches by UTF-8 bytes,
    # not just by number of PDF text blocks.
    batches = []
    current = []
    current_bytes = 0
    for job in jobs:
        text_bytes = len(job["text"].encode("utf-8")) + 100
        if current and (current_bytes + text_bytes > MAX_BATCH_BYTES or len(current) >= MAX_BATCH_ITEMS):
            batches.append(current)
            current, current_bytes = [], 0
        # Send a single long block by itself instead of rejecting the PDF.
        # This source block is below DeepL's overall request-size limit.
        if text_bytes > MAX_BATCH_BYTES:
            if current:
                batches.append(current)
                current, current_bytes = [], 0
            batches.append([job])
            continue
        current.append(job)
        current_bytes += text_bytes
    if current:
        batches.append(current)

    print(f"DeepL-Anfragen: {len(batches)} (max. {MAX_BATCH_BYTES} Bytes je Anfrage)")
    done = 0
    for batch_no, batch in enumerate(batches, 1):
        print(f"Übersetze Paket {batch_no}/{len(batches)} | Blöcke {done+1}–{done+len(batch)} / {len(jobs)}")
        translated.extend(translate_batch([j["text"] for j in batch]))
        done += len(batch)
        time.sleep(0.15)
    for job, text in zip(jobs, translated):
        job["translated"] = text

    per_page = {}
    for job in jobs:
        per_page.setdefault(job["page"], []).append(job)

    overflow = []
    for pno, items in per_page.items():
        page = doc[pno]
        # Transparent redaction removes text only; original images/vector art remain.
        for item in items:
            page.add_redact_annot(item["rect"], fill=False, cross_out=False)
        page.apply_redactions(images=0, graphics=0, text=0)

        for item in items:
            rect = fitz.Rect(item["rect"])
            rect.x0 += 0.5; rect.x1 -= 0.5
            rect.y0 += 0.2; rect.y1 -= 0.2
            rgb = ((item["color"] >> 16 & 255)/255, (item["color"] >> 8 & 255)/255, (item["color"] & 255)/255)
            font = "hebo" if item["bold"] else "helv"
            size = item["size"]
            placed = False
            while size >= 4.5:
                spare = page.insert_textbox(rect, item["translated"], fontname=font,
                    fontsize=size, color=rgb, lineheight=1.0, overlay=True)
                if spare >= 0:
                    placed = True
                    break
                size -= 0.5
            if not placed:
                overflow.append((pno+1, item["translated"]))
                print(f"WARNUNG: Textüberlauf auf Seite {pno+1}, Block {item['block']+1}")

    target = OUTPUT_DIR / f"{source.stem}_DE.pdf"
    meta = doc.metadata or {}
    meta.update({"title": f"{source.stem} – Deutsche Übersetzung",
                 "subject": "Automatisch übersetzte Arbeitsfassung – fachlich zu prüfen"})
    doc.set_metadata(meta)
    doc.save(target, garbage=4, deflate=True)
    doc.close()
    if overflow:
        report = OUTPUT_DIR / "text_overflow_review.txt"
        report.write_text("\n\n".join(f"SEITE {p}:\n{t}" for p,t in overflow), encoding="utf-8")
    print(f"PDF erstellt: {target} ({target.stat().st_size:,} Bytes)")
    print(f"Überlauf-Blöcke: {len(overflow)}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FEHLER: {exc}", file=sys.stderr)
        raise
