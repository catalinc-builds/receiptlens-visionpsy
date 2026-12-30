# DoraHacks submission: ReceiptLens

Hackathon: VisionPsy Hackathon: Build Agents That See (Tether / QVAC), https://dorahacks.io/hackathon/visionpsy/detail
Track: **Everyday apps**

**Status: NOT submitted.** Submissions open on 11 January 2027 at 12:00 UTC (14:00 Bucharest time) and close on 17 January 2027 at 16:00 UTC (18:00 Bucharest time). Registration is open before then (pre-registration started on 18 December 2026).

## Links

- GitHub repository: https://github.com/catalinc-builds/receiptlens-visionpsy
- Demo video (1:41, captioned MP4, GitHub release asset): https://github.com/catalinc-builds/receiptlens-visionpsy/releases/download/v0.1/receiptlens-demo.mp4

## Form fields

**Project name:** ReceiptLens

**Short description:** A local receipt reader built on QVAC VisionPsy2-850M. It checks the model's own arithmetic, re-reads an enhanced image when the numbers don't add up, and flags receipts for human review when the total is missing or still inconsistent.

**Track:** Everyday apps

### 1. Project: who it helps, what was reused, what was built

ReceiptLens helps anyone who enters receipts by hand for expenses, budgeting or bookkeeping, for example freelancers and small teams. It also helps people who don't want photos of their purchases sent to a cloud service. It turns a receipt photo into a structured record (merchant, date, line items, quantities, subtotal, discount, tax, total) entirely on the user's own computer.

Reused: the QVAC VisionPsy2-850M model (GGUF Q8_0 weights and mmproj, Apache-2.0), the prebuilt llama.cpp b11938 `llama-server` (MIT), and Python with Pillow.

Built for this hackathon: the ReceiptLens agent. It covers the extraction prompt, JSON parsing and normalization, deterministic arithmetic and completeness checks, the enhanced re-read loop, the "is the TOTAL visible?" check, and the ACCEPTED / NEEDS_REVIEW decision. Also built: the synthetic evaluation set with ground truth, the separate checker and report generator, the unit tests, the demo video and this documentation. Everything was built between 29 and 30 December 2026, before the submission window. During 11–17 January we plan to make a meaningful improvement, such as better quantity handling and tests on real receipt photos, before submitting.

### 2. Demo video

https://github.com/catalinc-builds/receiptlens-visionpsy/releases/download/v0.1/receiptlens-demo.mp4 (1:41). It shows a clean receipt, a tricky phone-photo receipt where the first read is wrong and the re-read fixes it, a heavily blurred receipt sent to review, and a receipt cut off at the bottom.

### 3. Code

https://github.com/catalinc-builds/receiptlens-visionpsy

- Setup: `./setup.sh`
- Run: `./run.sh eval/images/r01_clean.png`
- Rebuild the report from saved outputs: `./run.sh --eval --reuse`
- Device: Linux x86_64 VM, 8 vCPU Intel Xeon, 15 GB RAM, CPU only, 8 threads
- Model: QVAC VisionPsy2-850M, GGUF Q8_0 + mmproj Q8_0, llama.cpp b11938 llama-server, greedy decoding, thinking off
- Prompts: `receiptlens/agent.py` (`PROMPT_EXTRACT`, `PROMPT_REREAD`, `PROMPT_TOTAL_VISIBLE`)
- What each tool does: see the README section "How it works"

### 4. Results

Results file: `RESULTS.md` in the repository (https://github.com/catalinc-builds/receiptlens-visionpsy/blob/main/RESULTS.md). Raw outputs for every receipt are in `results/raw/`.

On 14 synthetic receipts, all amounts were correct on 11/14 with raw VisionPsy2 and on 13/14 after the agent's checks and re-read. The agent accepted 11 records, all correct, and sent 3 to review: the heavily blurred receipt and the 2 receipts cut off at the bottom. Quantities are the weak spot: they were correct on 9/14.

### Form question: model setup

VisionPsy2-850M (qvac/VisionPsy2-850M-GGUF, Q8_0 language model plus Q8_0 mmproj) runs locally through llama.cpp b11938 llama-server on CPU. The image is sent before the text, decoding is greedy (temperature 0), and thinking is off. Each receipt takes 2 VisionPsy2 calls: JSON extraction, then a yes/no question about whether the TOTAL is visible. If the arithmetic checks fail, there is a third call, a re-read of an enhanced image. The average is about 113 s per receipt on an 8-vCPU VM. No other model is used.

### Form question: where to find the results

`RESULTS.md` in the repository: https://github.com/catalinc-builds/receiptlens-visionpsy/blob/main/RESULTS.md

### Form question: one difficult case for Research to improve

r10, a heavily blurred receipt (`eval/images/r10_heavy_blur.png`). We expected THE DAILY GRIND, 2026-08-19, five items, total 36.02, or a clear sign that the text was unreadable. VisionPsy2 returned confident, structured JSON with invented content: merchant "7 Merbour Walk", date 2020-06-29, items such as "Caramelized sugar", and total 147.72. The enhanced re-read gave a different wrong answer, with total 45.00. ReceiptLens caught both because the line items did not add up to the subtotal, and it marked the receipt NEEDS_REVIEW. We would like VisionPsy2 to give a calibrated "unreadable" or low-confidence signal on degraded images, and to separate quantity from pack size or dimensions in product names (for example "Free-range eggs 10" was read as qty 10).

### Optional fields

- Community Reach: left blank.
- Local gathering host: left blank (joined online).
