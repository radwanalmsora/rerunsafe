"""A stable Idempotency-Key lets the server ignore repeats."""
import requests

for customer in ["alice", "bob"]:
    requests.post("https://api.example.com/invoices",
                  json={"customer": customer},
                  headers={"Idempotency-Key": "invoice-2026-12-" + customer},
                  timeout=10).raise_for_status()
