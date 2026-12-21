# rerunsafe

**If your script dies halfway and you run it again, will it repeat what it already did?**

`rerunsafe` runs your Python script, kills it just before and just after every
`POST`, `PUT`, `PATCH` and `DELETE`, runs it again, and reports requests that
were **duplicated** or **lost**.

## Install

Windows (cmd):

    py -m pip install rerunsafe

macOS / Linux:

    python3 -m pip install rerunsafe

Install it in the **same environment** as your script's dependencies.

## Use

    rerunsafe test my_script.py
    rerunsafe test --root . jobs/send.py --month 12
    rerunsafe test --responses responses.json my_script.py

Options go before the script name. Everything after it is passed to your script.
If `rerunsafe` is not found on Windows, use `py -m rerunsafe test my_script.py`.

## Example

Run `rerunsafe test examples/unsafe.py`:

    Tested 2 request(s), 4 crash points.
    UNSAFE TO RERUN

    Crash after request #1:
      DUPLICATED x1  POST https://api.example.com/invoices
    ...

`examples/safe.py` passes because it sends a stable `Idempotency-Key`.

| Exit code | Meaning |
|---|---|
| 0 | No duplicated or lost requests at the tested crash points |
| 1 | Unsafe to rerun |
| 2 | Inconclusive (no verdict) |

## Fake responses

No `requests` or `httpx` call reaches the network. Each gets `200 {}` unless you
supply a file. Keys are `METHOD part-of-url`:

    {
      "GET /customers": {"json": [{"id": 1}]},
      "POST /invoices": {"status": 201, "json": {"id": "inv_1"}}
    }

## Read this before running

`rerunsafe` executes your code. It is **not a sandbox**.

- It copies the project folder and runs there, but files opened by absolute
  path, or outside that folder, are really changed.
- It blocks ordinary Python socket connections, but not subprocesses or C
  extensions (for example some database drivers).
- Use test credentials and test data, never production.

## Limits (0.1.0)

- Python scripts, `requests` and `httpx` (default transports) only.
- Database writes, emails and file side effects are not analysed.
- Requests must be the same from one run to the next.
- On Windows, local (loopback) connections are not blocked.
- An `Idempotency-Key` is assumed to be honoured by your server. Check that it is.
- Retries of one request without a key are each counted as a separate effect.
- A PASS covers only the tested crash points. It is not a proof of safety.

## Develop

    python -m pip install -e ".[test]"
    python -m pytest

## License

MIT
