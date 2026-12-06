"""Download SEC company facts for the peer companies into data/raw/.

The SEC asks for a contact in the User-Agent. Set it first:
    export SEC_CONTACT="Your Name your.email@example.com"
"""
import os
import time
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
CIKS = ["0001297996", "0001101239"]   # Digital Realty, Equinix

contact = os.environ.get("SEC_CONTACT")
if not contact:
    raise SystemExit("Set SEC_CONTACT to your name and email (SEC requirement).")
for cik in CIKS:
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    req = urllib.request.Request(url, headers={"User-Agent": contact})
    (RAW / f"CIK{cik}.json").write_bytes(urllib.request.urlopen(req).read())
    print("saved", cik)
    time.sleep(0.5)
