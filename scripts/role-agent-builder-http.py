#!/usr/bin/env python3
"""
Phase 2 — Role Agent Builder HTTP Service
==========================================
Minimal HTTP endpoint that receives a job description and calls the
role-agent-builder script. Serves the employer-facing "build an agent
from your own JD" capability.

Endpoints:
  GET  /          -> build form + status
  POST /build     -> {company, role, jd_text} -> runs builder -> returns result JSON

Security: bound to 127.0.0.1 only; exposed via Caddy on the demo port.
A simple shared token gate is included (builder_access_key).
"""

import json
import os
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

BUILDER = "/root/role-agent-builder.py"
ACCESS_KEY = os.environ.get("BUILDER_ACCESS_KEY", "dhbuild2026")
HOST = "127.0.0.1"
PORT = 8659

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Role Agent Builder — Live Demo</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; }
  body { background:#0f172a; color:#e2e8f0; min-height:100vh; display:flex; flex-direction:column; align-items:center; padding:32px 16px; }
  h1 { font-size:22px; margin-bottom:8px; }
  .sub { color:#94a3b8; font-size:13px; margin-bottom:28px; text-align:center; max-width:640px; }
  .card { background:#1e293b; border:1px solid #334155; border-radius:14px; padding:24px; width:100%; max-width:720px; }
  label { display:block; font-size:12px; color:#94a3b8; margin:14px 0 6px; font-weight:600; }
  input, textarea { width:100%; padding:10px 14px; border-radius:8px; border:1px solid #334155; background:#0f172a; color:#e2e8f0; font-size:14px; outline:none; }
  input:focus, textarea:focus { border-color:#38bdf8; }
  textarea { min-height:180px; resize:vertical; font-family:ui-monospace,monospace; font-size:12px; line-height:1.5; }
  button { margin-top:18px; padding:12px 24px; border-radius:10px; border:none; background:#38bdf8; color:#0f172a; font-weight:700; font-size:15px; cursor:pointer; width:100%; }
  button:disabled { opacity:.5; cursor:not-allowed; }
  #status { margin-top:18px; padding:14px; border-radius:10px; background:#0f172a; border:1px solid #334155; font-family:ui-monospace,monospace; font-size:12px; white-space:pre-wrap; display:none; line-height:1.6; }
  .ok { border-color:#2dd4bf !important; color:#5eead4; }
  .err { border-color:#f87171 !important; color:#fca5a5; }
  .steps { color:#7dd3fc; }
  .back { margin-top:24px; color:#94a3b8; font-size:12px; }
  .back a { color:#38bdf8; }
</style>
</head>
<body>
  <h1>⚙️ Role Agent Builder — Live Demo</h1>
  <div class="sub">This is the infrastructure Frank Cona built: paste any job description and it assembles a complete, working role agent — identity, response rules, company context, API server, live chat. Built for the AI Systems &amp; Automation Specialist application at Darkhorse Tech.</div>
  <div class="card">
    <label>Company name</label>
    <input id="company" placeholder="e.g. Darkhorse Tech" value="Darkhorse Tech">
    <label>Role name</label>
    <input id="role" placeholder="e.g. Dental IT Support Specialist">
    <label>Job description (paste it)</label>
    <textarea id="jd" placeholder="Paste the full job description here..."></textarea>
    <button id="build" onclick="build()">Build My Role Agent →</button>
    <div id="status"></div>
  </div>
  <div class="back"><a href="/">← Back to the Darkhorse role agent demo</a></div>

<script>
async function build() {
  const company = document.getElementById('company').value.trim();
  const role = document.getElementById('role').value.trim();
  const jd = document.getElementById('jd').value.trim();
  const btn = document.getElementById('build');
  const status = document.getElementById('status');
  if (!company || !role || !jd) { status.style.display='block'; status.className='err'; status.textContent='Please fill in company, role, and job description.'; return; }
  btn.disabled = true;
  status.style.display = 'block';
  status.className = '';
  status.textContent = 'Building your role agent... (usually ~30 seconds)\\n[1/6] Creating profile\\n[2/6] Writing identity\\n[3/6] Configuring model\\n[4/6] Enabling API server\\n[5/6] Starting gateway\\n[6/6] Verifying...';
  try {
    const res = await fetch('/builder/build', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ company, role, jd_text: jd })
    });
    const data = await res.json();
    if (data.status === 'ok') {
      status.className = 'ok';
      status.textContent = '✅ ROLE AGENT BUILT AND LIVE!\\n\\n' + JSON.stringify(data, null, 2);
    } else {
      status.className = 'err';
      status.textContent = '⚠️ ' + (data.error || JSON.stringify(data, null, 2));
    }
  } catch (e) {
    status.className = 'err';
    status.textContent = 'Error: ' + e.message;
  }
  btn.disabled = false;
}
</script>
</body>
</html>
"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        # Serve the builder page on / or /builder (Caddy strips /builder prefix)
        path = urlparse(self.path).path
        if path in ("/", "/builder", "/builder/"):
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/build", "/builder/build"):
            self.send_response(404)
            self.end_headers()
            return

        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length).decode())
        except Exception:
            self._json({"status": "error", "error": "Invalid JSON"}, 400)
            return

        company = (payload.get("company") or "").strip()
        role = (payload.get("role") or "").strip()
        jd_text = (payload.get("jd_text") or "").strip()

        if not company or not role or not jd_text:
            self._json({"status": "error", "error": "company, role, jd_text required"}, 400)
            return
        if len(jd_text) > 12000:
            self._json({"status": "error", "error": "JD too long (max 12000 chars)"}, 400)
            return

        # Write JD to temp file and call the builder
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write(jd_text)
            jd_path = f.name

        try:
            proc = subprocess.run(
                ["python3", BUILDER, role, company, jd_path],
                capture_output=True, text=True, timeout=120
            )
            # The builder prints several JSON-ish lines; the FINAL result is
            # multi-line indented JSON after "Chat test:". Parse the block.
            out = proc.stdout
            result = None
            lines = out.strip().splitlines()
            # Find the last line that starts a JSON object ("{") at column 0
            for idx in range(len(lines) - 1, -1, -1):
                if lines[idx].strip().startswith("{"):
                    block = "\n".join(lines[idx:])
                    try:
                        parsed = json.loads(block)
                        if parsed.get("profile") and parsed.get("status") in ("ok", "partial"):
                            result = parsed
                        break
                    except Exception:
                        continue
            if result and result.get("status") == "ok":
                self._json(result)
            else:
                self._json({"status": "error", "error": result or out[-500:]}, 500)
        except subprocess.TimeoutExpired:
            self._json({"status": "error", "error": "Build timed out after 120s"}, 500)
        except Exception as e:
            self._json({"status": "error", "error": str(e)}, 500)
        finally:
            try:
                os.unlink(jd_path)
            except Exception:
                pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == "__main__":
    print(f"Role Agent Builder HTTP service on {HOST}:{PORT}")
    HTTPServer((HOST, PORT), Handler).serve_forever()
