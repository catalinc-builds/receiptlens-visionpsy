"""ReceiptLens command line."""
import argparse, json, os, sys
from . import model, agent


def fmt_record(rec):
    if rec is None:
        return "  (no parseable answer)"
    out = [f"  merchant: {rec['merchant']}", f"  date:     {rec['date']}"]
    for it in rec["items"]:
        t = "-" if it["total"] is None else f"{it['total']:.2f}"
        out.append(f"    {it['qty']} x {it['name']:<28} {t:>8}")
    for k in ("subtotal", "discount", "tax", "total"):
        v = rec[k]
        out.append(f"  {k + ':':<10}{'-' if v is None else f'{v:.2f}':>8}")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="ReceiptLens: local receipt reader with VisionPsy2-850M")
    ap.add_argument("images", nargs="+", help="receipt image(s)")
    ap.add_argument("--json", action="store_true", help="print the full JSON result")
    ap.add_argument("--out", help="write the full JSON result to this file")
    ap.add_argument("--keep-server", action="store_true", help="leave llama-server running afterwards")
    a = ap.parse_args(argv)
    started = model.ensure_server()
    results = []
    try:
        for img in a.images:
            print(f"ReceiptLens <- {img}")
            r = agent.run(img)
            results.append(r)
            first = r["calls"][0]
            print("\nOriginal VisionPsy2 answer (pass 1):")
            print(first["raw_answer"])
            print(f"\nFinal result [{r['status']}] (from {r['chosen_answer']}):")
            print(fmt_record(r["record"]))
            if r["corrections"]:
                print("\nCorrections / normalizations:")
                for c in r["corrections"]:
                    print("  - " + c)
            if r["problems"]:
                print("\nOpen problems:")
                for p in r["problems"]:
                    print("  - " + p)
            print(f"\nTime: {r['seconds']} s on CPU\n")
    finally:
        if started and not a.keep_server:
            model.stop_server()
    if a.out:
        with open(a.out, "w") as f:
            json.dump(results, f, indent=2)
    if a.json:
        print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
