"""Runs inside the child process: fakes HTTP, blocks the network, crashes on cue."""

import hashlib
import json
import os
import runpy
import socket
import sys
import threading

CRASH_EXIT = 87
MUTATING = {"POST", "PUT", "PATCH", "DELETE"}

_lock = threading.Lock()
_count = 0


def _log(entry):
    with open(os.environ["RERUNSAFE_LEDGER"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def _load_rules():
    path = os.environ.get("RERUNSAFE_RESPONSES")
    if not path:
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _handle(rules, method, url, body, idem_key):
    """Record one request and return (status, payload) for the fake response."""
    global _count
    method = method.upper()
    status, payload = 200, {}
    for rule, reply in rules.items():
        verb, _, part = rule.partition(" ")
        if verb.upper() == method and part in url:
            status, payload = reply.get("status", 200), reply.get("json", {})
            break
    if method not in MUTATING:
        return status, payload

    if body is None:
        body = b""
    elif isinstance(body, str):
        body = body.encode()
    elif not isinstance(body, bytes):
        _log({"kind": "unsupported", "what": "streaming request body"})
        body = b""

    with _lock:
        _count += 1
        here = _count == int(os.environ.get("RERUNSAFE_CRASH_AT", "0"))
        when = os.environ.get("RERUNSAFE_CRASH_WHEN")
        if here and when == "before":
            os._exit(CRASH_EXIT)  # the request never reached the server
        _log({
            "kind": "request",
            "method": method,
            "url": url,
            "body": hashlib.sha256(body).hexdigest(),
            "key": idem_key,
        })
        if here and when == "after":
            os._exit(CRASH_EXIT)  # server did the work, script never heard back
    return status, payload


def _patch_requests(rules):
    try:
        import requests
        from requests.adapters import HTTPAdapter
    except ImportError:
        return

    def send(self, request, **kwargs):
        status, payload = _handle(
            rules, request.method, request.url, request.body,
            request.headers.get("Idempotency-Key"))
        response = requests.Response()
        response.status_code = status
        response._content = json.dumps(payload).encode()
        response.headers["Content-Type"] = "application/json"
        response.encoding = "utf-8"
        response.url = request.url
        response.request = request
        return response

    HTTPAdapter.send = send


def _patch_httpx(rules):
    try:
        import httpx
    except ImportError:
        return

    def reply(request, body):
        status, payload = _handle(
            rules, request.method, str(request.url), body,
            request.headers.get("Idempotency-Key"))
        return httpx.Response(status, json=payload, request=request)

    def handle(self, request):
        return reply(request, request.read())

    async def handle_async(self, request):
        return reply(request, await request.aread())

    httpx.HTTPTransport.handle_request = handle
    httpx.AsyncHTTPTransport.handle_async_request = handle_async


def _block_network():
    """Safety net for smtplib, urllib and other pure-Python clients."""
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def refuse(address):
        _log({"kind": "unsupported", "what": "network connection to %r" % (address,)})
        raise ConnectionRefusedError("rerunsafe blocked a real network connection")

    def is_local_only(sock):
        return sock.family not in (socket.AF_INET, socket.AF_INET6)

    def loopback_ok(address):
        # asyncio on Windows connects to itself over loopback
        return sys.platform == "win32" and address[0] in ("127.0.0.1", "::1")

    def connect(sock, address):
        if is_local_only(sock) or loopback_ok(address):
            return real_connect(sock, address)
        refuse(address)

    def connect_ex(sock, address):
        if is_local_only(sock) or loopback_ok(address):
            return real_connect_ex(sock, address)
        refuse(address)

    socket.socket.connect = connect
    socket.socket.connect_ex = connect_ex


def main():
    script, args = sys.argv[1], sys.argv[2:]
    rules = _load_rules()
    _patch_requests(rules)
    _patch_httpx(rules)
    _block_network()
    sys.argv = [script] + args
    sys.path[0] = os.path.dirname(os.path.abspath(script))
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
