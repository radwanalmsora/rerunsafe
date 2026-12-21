"""Sends invoices and saves progress afterwards. A crash in between duplicates one."""
from pathlib import Path

import requests

done_file = Path("done.txt")
done = done_file.read_text().split() if done_file.exists() else []

for customer in ["alice", "bob"]:
    if customer in done:
        continue
    requests.post("https://api.example.com/invoices",
                  json={"customer": customer}, timeout=10).raise_for_status()
    with done_file.open("a") as fh:
        fh.write(customer + "\n")
