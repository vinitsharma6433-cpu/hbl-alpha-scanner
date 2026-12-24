---
name: hbl-scan-check
description: "Runs, reviews and changes the HBL-Finder v6 stock scanner. Use for score, quality tag, 5-year trend, cash quality (CFO/PAT), result date, report, snapshot or daily email questions."
---

# HBL scan check
## Map
- `hbl_finder_v6.py`: scan, score, report, email. `make_pdf_report.py`: PDF. `entry_exit_calc.py`, `peak_trough.py`, `journal.py`: tools. `universe_1000.txt`: stock list.

## Know this first
- Without `--tickers universe_1000.txt` the scan uses a 5-stock fallback list. Check the command in `.github/workflows/daily_mail.yml` before trusting the daily mail.
- Running the file also tries to send the email. Leave the email secrets unset in a test.

## Steps
1. `pip install -r requirements.txt`. Test on a small ticker file of 3 to 5 names, not all 1000.
2. For a surprising score, open that company's reported numbers and compare revenue, PAT and CFO by hand.
3. Changing a score rule: run old and new on the same list, show which names moved and why.
4. Keep `snapshot_*.csv`. `--verify` uses them to check past picks; report the misses too.

## Must stay true
- QUALITY = trend up and real cash. CYCLICAL TRAP = good quarter but 5-year fall. CASH PROBLEM = profit not backed by cash.
- "No fresh result" is a valid answer, not a failure.
- Promoter holding and pledge are not in this data; check them separately.
- Output is a list of candidates to study, not buy or sell advice. Keep that wording.
- Never fill a missing number with a guess. Show "not available".
- Give the date and source of every figure.

## Finish
- Work on a new branch, never straight on the default branch. Show the owner the diff in plain words.
- Say honestly what was tested and what was not. Never print or commit secrets.
