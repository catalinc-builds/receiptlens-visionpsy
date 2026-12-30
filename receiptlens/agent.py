"""ReceiptLens agent: VisionPsy2 reads the receipt, deterministic checks audit the answer,
and the agent decides whether to accept, re-read an enhanced image, or ask a human."""
import json, os, re, tempfile
from PIL import Image, ImageOps, ImageFilter, ImageEnhance
from . import model

PROMPT_EXTRACT = (
    "Read this receipt. Return ONLY a JSON object with keys: merchant (string), date (YYYY-MM-DD), "
    "items (list of {name, qty, total}), subtotal, discount, tax, total (numbers, use null if not visible). "
    "qty is the number of units bought, not a size printed in the product name. "
    "total is the line price for all units of that item. Use a dot as decimal separator."
)
PROMPT_REREAD = (
    "This is an enhanced copy of a receipt photo. Read it carefully line by line. Return ONLY a JSON object "
    "with keys: merchant (string), date (YYYY-MM-DD), items (list of {name, qty, total}), subtotal, discount, "
    "tax, total (numbers, use null if a value is not visible or cut off). qty is the number of units bought, "
    "not a size printed in the product name. Use a dot as decimal separator."
)
PROMPT_TOTAL_VISIBLE = (
    "Look at the bottom part of this receipt. Is a line labelled TOTAL (the final amount to pay) visible "
    "together with its amount? Answer with one word: yes or no."
)

TOL = 0.02


def parse_number(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    s = str(v).strip()
    if not s or s.lower() in ("null", "none", "n/a", "not visible"):
        return None
    neg = s.startswith("-") or s.endswith("-")
    s = re.sub(r"[^0-9.,]", "", s)
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = head.replace(",", "") + "." + tail if len(tail) == 2 else s.replace(",", "")
    try:
        x = round(float(s), 2)
    except ValueError:
        return None
    return -x if neg else x


def parse_qty(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    s = str(v).strip().lower()
    m = re.fullmatch(r"(\d+)\s*(x|pcs|pc)?", s)
    return int(m.group(1)) if m else None


def extract_json(text):
    text = text.strip()
    fence = chr(96) * 3
    text = text.replace(fence + "json", "").replace(fence, "").strip()
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    return None
    return None


def normalize(raw):
    """Turn the model's JSON into a canonical record. Records every fix as a 'normalization'."""
    notes = []
    if not isinstance(raw, dict):
        return None
    rec = {"merchant": (str(raw.get("merchant")).strip() if raw.get("merchant") else None),
           "date": (str(raw.get("date")).strip() if raw.get("date") else None),
           "items": [], "subtotal": parse_number(raw.get("subtotal")),
           "discount": parse_number(raw.get("discount")), "tax": parse_number(raw.get("tax")),
           "total": parse_number(raw.get("total"))}
    if rec["discount"] is not None and rec["discount"] < 0:
        rec["discount"] = -rec["discount"]
        notes.append("discount written as a negative number; stored as a positive amount")
    items = raw.get("items") if isinstance(raw.get("items"), list) else []
    for it in items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("name", "")).strip()
        qty = parse_qty(it.get("qty"))
        m = re.match(r"^(\d+)\s*[xX]\s+(.*)$", name)
        if m:
            prefix = int(m.group(1))
            name = m.group(2).strip()
            if qty != prefix:
                notes.append(f"qty for '{name}' taken from the '{prefix} x' prefix (model qty was {it.get('qty')!r})")
                qty = prefix
        if qty is None:
            notes.append(f"qty for '{name}' was {it.get('qty')!r}; assumed 1")
            qty = 1
        rec["items"].append({"name": name, "qty": qty, "total": parse_number(it.get("total"))})
    rec["normalizations"] = notes
    return rec


def audit(rec):
    """Deterministic checks. Returns list of problems (empty = consistent)."""
    problems = []
    if rec is None:
        return ["model answer is not valid JSON"]
    if not rec["items"]:
        problems.append("no line items read")
    if rec["total"] is None:
        problems.append("total missing")
    missing = [it["name"] for it in rec["items"] if it["total"] is None]
    if missing:
        problems.append("line price missing for: " + ", ".join(missing))
    if rec["items"] and not missing:
        s = round(sum(it["total"] for it in rec["items"]), 2)
        if rec["subtotal"] is not None and abs(s - rec["subtotal"]) > TOL:
            problems.append(f"line items sum to {s:.2f} but subtotal reads {rec['subtotal']:.2f}")
        base = rec["subtotal"] if rec["subtotal"] is not None else s
        disc = rec["discount"] or 0.0
        if rec["total"] is not None:
            expect = round(base - disc + (rec["tax"] or 0.0), 2)
            if abs(expect - rec["total"]) > TOL:
                if abs(round(base - disc, 2) - rec["total"]) > TOL:
                    problems.append(f"subtotal - discount + tax = {expect:.2f} but total reads {rec['total']:.2f}")
    return problems


def enhance(path):
    img = Image.open(path).convert("L")
    img = ImageOps.autocontrast(img, cutoff=1)
    w, h = img.size
    img = img.resize((w * 2, h * 2), Image.LANCZOS)
    img = img.filter(ImageFilter.UnsharpMask(radius=3, percent=180, threshold=2))
    img = ImageEnhance.Contrast(img).enhance(1.4)
    fd, out = tempfile.mkstemp(suffix=".png", prefix="receiptlens_")
    os.close(fd)
    img.convert("RGB").save(out)
    return out


def _read(path, prompt, calls, label):
    text, secs, usage = model.ask(path, prompt)
    raw = extract_json(text)
    rec = normalize(raw)
    problems = audit(rec)
    calls.append({"step": label, "prompt": prompt, "raw_answer": text, "seconds": secs,
                  "parsed": rec, "problems": problems})
    return rec, problems


def run(image_path, log=print):
    calls = []
    corrections = []
    rec, problems = _read(image_path, PROMPT_EXTRACT, calls, "1-extract")
    log(f"  pass 1: {'consistent' if not problems else '; '.join(problems)}")
    chosen = "pass 1"
    if problems:
        enh = enhance(image_path)
        try:
            rec2, problems2 = _read(enh, PROMPT_REREAD, calls, "2-reread-enhanced")
        finally:
            os.unlink(enh)
        log(f"  pass 2 (enhanced re-read): {'consistent' if not problems2 else '; '.join(problems2)}")
        if not problems2 or (rec is None and rec2 is not None) or len(problems2) < len(problems):
            if rec2 is not None:
                corrections.append("first answer failed the arithmetic/completeness checks; used the enhanced re-read")
                rec, problems, chosen = rec2, problems2, "pass 2"
    vis_text, secs, _ = model.ask(image_path, PROMPT_TOTAL_VISIBLE, max_tokens=8)
    visible = vis_text.strip().lower().startswith("y")
    calls.append({"step": "3-total-visible", "prompt": PROMPT_TOTAL_VISIBLE, "raw_answer": vis_text,
                  "seconds": secs, "parsed": {"total_visible": visible}, "problems": []})
    status = "ACCEPTED"
    if rec is None or problems:
        status = "NEEDS_REVIEW"
    if not visible:
        if rec is not None and rec.get("total") is not None:
            corrections.append(f"model said the TOTAL line is not visible, but the extraction reported total {rec['total']:.2f}; total cleared")
            rec["total"] = None
        status = "NEEDS_REVIEW"
        problems = list(problems) + ["TOTAL line not visible in the image"]
    if rec is not None and rec.get("normalizations"):
        corrections.extend(rec["normalizations"])
    result = {"image": image_path, "status": status, "chosen_answer": chosen, "record": rec,
              "problems": problems, "corrections": corrections, "calls": calls,
              "seconds": round(sum(c["seconds"] for c in calls), 2)}
    log(f"  total visible: {visible} -> {status}")
    return result
