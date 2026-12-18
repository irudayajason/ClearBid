"""E-08 / NFR-16 (P8, decision D-015): a real Docling parse runs with the network cut off.

The parse runs in a child process in which every outbound connection except to this machine raises, and Hugging Face
is told to stay offline. It loads Docling's models from the local cache and parses a generated PDF. Slow (the models
load, about half a minute), so it runs only with TIP_OFFLINE_TEST=1.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from pdfgen import lines, write_pdf

CHILD = r'''
import json, socket, sys
blocked = []
real = socket.socket.connect
def guard(self, addr):
    host = addr[0] if isinstance(addr, tuple) else str(addr)
    if host not in ("127.0.0.1", "::1", "localhost"):
        blocked.append(host)
        raise OSError("network disabled for the offline test: " + host)
    return real(self, addr)
socket.socket.connect = guard
socket.create_connection = lambda *a, **k: (_ for _ in ()).throw(OSError("network disabled"))
sys.path.insert(0, sys.argv[2])
from pathlib import Path
from docintel.pipeline import parse_pdf
cdr, m = parse_pdf(Path(sys.argv[1]), "11111111-1111-4111-8111-111111111111", device="cpu")
print(json.dumps({"blocks": len(cdr["blocks"]), "failed": cdr["coverage"]["failed_pages"], "parser": cdr["parser"]["name"],
                  "blocked": blocked, "parse_s": m.get("parse_s")}))
'''


@pytest.mark.skipif(os.environ.get("TIP_OFFLINE_TEST") != "1", reason="slow: set TIP_OFFLINE_TEST=1")
def test_docling_parse_with_the_network_cut_off(tmp_path):
    pdf = write_pdf(tmp_path / "offline.pdf", [lines(1), lines(2)])
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, "-c", CHILD, str(pdf), str(Path(__file__).resolve().parents[1])],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900)
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["parser"] == "docling" and out["failed"] == [] and out["blocks"] >= 2
    assert out["blocked"] == []                          # nothing even tried to reach the internet
