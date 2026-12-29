import http.client
import html
import json
from urllib.parse import urlencode
import socket
import re
import subprocess
import tempfile
import time
from pathlib import Path


binary = Path(__file__).resolve().with_name("hemlog")
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "index.md").write_text("# Home\n\n[Other](</Other Page>) #Garden")
    (root / "Other Page.md").write_text("Text")
    tasks = root / "Tasks.md"
    tasks.write_text("#Garden\n\n- [ ] First\n- [ ] Other\n")
    (root / "secret.md.pgp").write_bytes(b"private")
    (root / "widget.html").write_text("<b>Before</b>")
    (root / "public").mkdir()
    (root / "public/logo.png").write_bytes(b"\x89PNG")
    cmd = [binary, "-source", root]
    out = root / "site"
    subprocess.run([*cmd, "-build", out], check=True)
    assert (out / "public/logo.png").read_bytes() == b"\x89PNG"
    assert not (out / "secret").exists()
    for bad in [out, root / "public/out"]:
        assert subprocess.run([*cmd, "-build", bad], capture_output=True).returncode == 2
    for flags in [[], ["-readonly"]]:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            addr = "%s:%s" % sock.getsockname()
        proc = subprocess.Popen([*cmd, "-bind", addr, "-custom.head", "widget.html", *flags])
        try:
            conn = http.client.HTTPConnection(addr, timeout=3)
            for attempt in range(100):
                try:
                    conn.request("GET", "/revision")
                    assert conn.getresponse().read()
                    break
                except (ConnectionError, http.client.RemoteDisconnected):
                    conn.close()
                    if proc.poll() is not None or attempt == 99:
                        raise
                    time.sleep(.01)

            def request(path, status=200, body=None, headers=None):
                conn.request("GET" if body is None else "POST", path, body, headers or {})
                r = conn.getresponse()
                data = r.read()
                assert r.status == status, (path, r.status, data[:150])
                return data, r.headers

            home = request("/")[0]
            assert b"Home" in home
            assert b"Backlinks" in request("/Other%20Page/")[0]
            assert b"Tasks" in request("/+/tag/garden/")[0]
            request("/secret.md.pgp", 404)
            request("/Other%20Page.md", 404)
            assert b"PNG" in request("/public/logo.png")[0]
            request("/missing", 404)
            edit = "/+/edit/Other%20Page/"
            if flags:
                request(edit, 404)
                request(edit, 404, "readonly")
                request("/+/todo", 404, "page=Tasks&pos=11")
                assert b'hx-post="/+/todo"' not in request("/Tasks/")[0]
                continue
            data, headers = request(edit)
            assert data == b"Text"
            request(edit, 403, "invalid origin")
            token = re.search(rb'name="csrf-token" content="([^"]+)"', home)[1].decode()
            valid = {"Origin": "http://" + addr, "X-Hemlog": headers["X-Hemlog"], "X-CSRF-Token": token}
            assert b"<b>Before</b>" in home
            (root / "widget.html").write_text("<b>After</b>")
            assert b"<b>After</b>" in request("/")[0]
            def task_form():
                body = request("/Tasks/")[0].decode()
                attrs = re.search(r'hx-post="/\+/todo" hx-vals="([^"]+)"', body)[1]
                return urlencode(json.loads(html.unescape(attrs)), encoding="utf-8") + "&checked=on"
            stale = task_form()
            tasks.write_text("#Garden\n\n- [ ] Other\n- [ ] First\n")
            request("/+/todo", 409, stale, valid)
            request("/+/todo", 200, task_form(), valid)
            assert "- [x] Other" in tasks.read_text()
            request(edit, 200, "Changed", valid)
            request(edit, 409, "Stale", valid)
            assert b"Changed" in request("/Other%20Page/")[0]
            assert (root / "Other Page.md").read_text() == "Changed"
        finally:
            conn.close()
            proc.terminate()
            proc.wait(timeout=3)
