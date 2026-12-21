import shutil
from pathlib import Path

import pytest

from rerunsafe.cli import main
from rerunsafe.core import Inconclusive, check

EXAMPLES = Path(__file__).parent.parent / "examples"


def write(tmp_path, code):
    path = tmp_path / "job.py"
    path.write_text(code, encoding="utf-8")
    return path


def test_unsafe_example_is_reported(tmp_path):
    script = shutil.copy(EXAMPLES / "unsafe.py", tmp_path)
    result = check(script)
    assert [p["when"] for p in result["problems"]] == ["after", "after"]
    assert all(p["duplicated"] for p in result["problems"])
    assert not (tmp_path / "done.txt").exists()  # original folder untouched


def test_idempotency_key_passes():
    assert main(["test", str(EXAMPLES / "safe.py")]) == 0


def test_marking_done_too_early_loses_work(tmp_path):
    script = write(tmp_path, """
import os, requests
if not os.path.exists("done"):
    open("done", "w").close()
    requests.post("https://api.example.com/pay")
""")
    result = check(script)
    assert any(p["lost"] for p in result["problems"])


def test_httpx_sync_and_async(tmp_path):
    pytest.importorskip("httpx")
    script = write(tmp_path, """
import asyncio, httpx
httpx.post("https://api.example.com/a", json={"x": 1})
async def go():
    async with httpx.AsyncClient() as c:
        await c.post("https://api.example.com/b")
asyncio.run(go())
""")
    assert check(script)["requests"] == 2


@pytest.mark.parametrize("code", [
    "print('nothing')",
    "raise SystemExit(3)",
    "import uuid, requests\nrequests.post('https://x.test/' + uuid.uuid4().hex)",
    "import urllib.request, socket\ns = socket.socket()\ntry:\n s.connect(('192.0.2.1', 80))\nexcept OSError:\n pass",
])
def test_inconclusive(tmp_path, code):
    with pytest.raises(Inconclusive):
        check(write(tmp_path, code))
