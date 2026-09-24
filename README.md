# Quant Prop Farm — Phase 1 (data + costs)

## On your computer (one time)
    cd propfarm
    python -m pip install -r requirements.txt
    python -m pytest -q                       # should print: 10 passed

## Get 1 year of real MNQ data (Databento)
1. Sign up at databento.com, create an API key.
2. Save it (input is hidden, never shows on screen): `python main.py setup key`
3. Check the price first (no charge):  `python main.py data cost --symbols MNQ --start 2025-09-01 --end 2026-09-01`
4. Download + build + validate + store: `python main.py data fetch --asset futures --symbols MNQ --start 2025-09-01 --end 2026-09-01`
   (shows the price and waits for you to type `yes`; refuses anything over $25 unless you pass `--max-cost`)
5. Gate: `python main.py gate phase1 --symbol MNQ`

Free quick look without Databento (only ~60 days of 5m, unadjusted): `python main.py data fetch --asset futures --symbols MNQ --source yahoo`
Have a CSV export instead? `python main.py data import-csv --file mnq_1m.csv --symbol MNQ --tz America/New_York`
