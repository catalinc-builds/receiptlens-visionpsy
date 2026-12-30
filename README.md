# ReceiptLens

**Local receipt reader with self-checking, built on QVAC VisionPsy2-850M.** Track: *Everyday apps* (VisionPsy Hackathon, DoraHacks).

ReceiptLens turns a receipt photo into a structured expense record (merchant, date, line items, subtotal, discount, tax, total). It runs **entirely on your own computer**: VisionPsy2-850M runs through llama.cpp on the CPU, and no image leaves the machine. That matters because receipts can show where you shop, what medicine you buy and how much you spend.

The model reads the receipt. The app then **checks the model's arithmetic**. If the numbers don't add up, it re-reads an enhanced copy of the image. If they still don't add up, or the TOTAL line is missing, it marks the record **NEEDS_REVIEW** instead of silently saving a wrong number.

## How it works

1. **Extract.** VisionPsy2 gets the image and a prompt asking for JSON: `merchant, date, items[{name, qty, total}], subtotal, discount, tax, total`. Decoding is greedy (temperature 0) and thinking is off.
2. **Normalize.** Deterministic code parses numbers (including comma decimals and currency symbols). It moves a "3 x" prefix from the name into qty, treats a size such as "500g" in the qty field as quantity 1, and logs each change.
3. **Audit.** Deterministic checks look at whether the line items add up to the subtotal, whether subtotal − discount + tax equals the total, and whether the total or any line price is missing.
4. **Re-read if needed.** If the audit finds a problem, the image is converted to grayscale, autocontrasted, upscaled 2x, sharpened and contrast-boosted. VisionPsy2 then reads it again with a "read carefully line by line" prompt. The re-read is used if it has fewer problems.
5. **Visibility check.** A separate yes/no question asks VisionPsy2 whether a TOTAL line is visible. If the answer is no, the total is cleared and the record goes to review. This catches receipts whose bottom is cut off.
6. **Decide.** The result is **ACCEPTED** if the checks pass and the TOTAL is visible. Otherwise it is **NEEDS_REVIEW**, and the open problems are listed.

VisionPsy2 does all the reading: the extraction, the re-read and the visibility question. The checks, the image enhancement and the decision rules are plain Python.

## Setup

Requirements: Linux or macOS, Python 3.10+ with Pillow, about 1 GB of disk for the model, and about 2 GB of RAM. No GPU is needed.

```bash
./setup.sh     # downloads llama.cpp b11938 (prebuilt CPU) and the VisionPsy2-850M Q8_0 GGUF + mmproj from Hugging Face
```

## Run

```bash
./run.sh eval/images/r01_clean.png          # one receipt: prints the original model answer, the final result and any corrections
./run.sh img1.png img2.jpg --json           # several receipts, full JSON
./run.sh --eval --reuse                    # rebuild RESULTS.md from the saved raw results (no inference)
./run.sh --eval                            # rerun the model on all 14 evaluation receipts (about 25 min on CPU)
python3 -m unittest discover -s tests      # unit tests for parsing and checks (no model needed)
```

Environment variables: `LLAMA_SERVER` (path to llama-server), `RECEIPTLENS_MODELS`, `RECEIPTLENS_PORT` (default 8091), `RECEIPTLENS_THREADS`.

## Device, model and prompts

- **Device used for the results:** Linux x86_64 VM, 8 vCPU Intel Xeon (AVX-512), 15 GB RAM, CPU only, 8 threads.
- **Model:** [qvac/VisionPsy2-850M-GGUF](https://huggingface.co/qvac/VisionPsy2-850M-GGUF), files `VisionPsy2-850M-q8_0.gguf` and `mmproj-VisionPsy2-850M-q8.gguf` (Apache-2.0).
- **Runtime:** llama.cpp b11938 `llama-server` with `--jinja`, context 8192, image tokens 64 to 16384.
- **Prompts:** see `PROMPT_EXTRACT`, `PROMPT_REREAD` and `PROMPT_TOTAL_VISIBLE` in [`receiptlens/agent.py`](receiptlens/agent.py). The image is sent before the text.

## Results (summary)

The evaluation set has **14 synthetic receipts** with exact ground truth: 5 clean, 2 phone-photo style, 1 rotated, 1 faded, 1 blurred, 1 heavily blurred, 1 low resolution and 2 with the bottom cut off. Full details are in [RESULTS.md](RESULTS.md), and the raw outputs are in [`results/raw/`](results/raw).

| | Raw VisionPsy2 (pass 1) | Final agent result |
|---|---|---|
| All amounts correct (items, subtotal, tax, total) | 11/14 | 13/14 |
| Total correct | 13/14 | 13/14 |
| Merchant / date correct | 13/14 / 13/14 | 13/14 / 13/14 |
| Quantities correct (by item position) | 9/14 | 9/14 |

- The agent marked 11 receipts ACCEPTED and 3 NEEDS_REVIEW. All 11 ACCEPTED records have correct amounts, and no wrong record was accepted.
- Both cut-off receipts and the heavily blurred one went to review.
- The re-read fixed 2 misread line prices (r06 photo, r08 faded).
- **Main weakness:** quantities. Pack sizes get read as quantities ("eggs 10" became qty 10), and quantities get copied from neighbouring lines. The arithmetic checks cannot catch these errors.
- Average time is about 113 s per receipt on this CPU.

The checker (`eval/evaluate.py`) is separate from the agent. It only reads the saved outputs and `eval/manifest.json`.

## Repository layout

```
receiptlens/        agent (agent.py), llama-server backend (model.py), CLI (__main__.py)
eval/               make_receipts.py (synthetic set generator), images/, manifest.json (ground truth), evaluate.py (checker)
results/raw/        saved agent output for each receipt, including every model answer
RESULTS.md          full test report with images, expected values, original answers, final results and failure modes
tests/              unit tests for parsing and checks
```

## Data and image licenses

All 14 evaluation images are **synthetic**. They were generated by `eval/make_receipts.py` with fictional merchant names, addresses and phone numbers (555 prefix), and they contain no personal data. They are released as **CC0-1.0**. No third-party photos are used.

## AI assistance disclosure

The code, the evaluation set generator, the test report, the README and the demo video were produced with the help of an AI coding assistant (Grok Bot), working on the author's behalf. The author set the goal and approved publishing. All reported numbers come from actual runs of VisionPsy2-850M on the evaluation set, and the raw outputs are included so they can be checked.

## License

Code: MIT. Model weights are not included and remain under Apache-2.0 (QVAC). llama.cpp is MIT.
