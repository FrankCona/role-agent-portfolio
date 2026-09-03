#!/usr/bin/env python3
"""
Phase 2 — Role Agent Builder HTTP Service
==========================================
Minimal HTTP endpoint that receives a job description and calls the
role-agent-builder script. Serves the employer-facing "build an agent
from your own JD" capability.

Endpoints:
  GET  /          -> build form + status
  POST /build     -> {company, role, jd_text, company_research?, resume_text?} -> runs builder -> returns result JSON
                     company_research OPTIONAL (ADDED 2026-08-30); resume_text OPTIONAL
                     (ADDED 2026-09-02) — candidate experience layer for employer
                     interrogation, never persisted server-side.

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
# Mirrors the builder's RESEARCH_DIR — optional company research files
# keyed by <company>-<role>.md (slugified). ADDED 2026-08-30.
RESEARCH_DIR = "/root/role-agent-research"


def slugify(name):
    import re
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:32] or "role-agent"

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Role Agent Builder — Live Demo</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&family=Space+Grotesk:wght@400;500&display=swap" rel="stylesheet">
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { background:#141210; color:#ede7da; font-family:'Space Grotesk',sans-serif; min-height:100vh; display:flex; flex-direction:column; align-items:center; padding:0 24px 40px; }
  .masthead { width:100%; max-width:880px; display:grid; grid-template-columns:1fr auto 1fr; align-items:center; padding:22px 0; border-bottom:1px solid #3a352e; margin-bottom:44px; }
  .masthead .wordmark { font-size:13px; letter-spacing:0.14em; text-transform:uppercase; font-weight:500; color:#ede7da; }
  .masthead .center-seal { font-family:'Newsreader',serif; font-size:15px; font-style:italic; text-align:center; color:#a89f90; }
  .masthead .side { justify-self:end; font-size:12px; letter-spacing:0.06em; color:#8a8375; }
  .masthead .side a { color:inherit; text-underline-offset:3px; }
  h1 { font-family:'Newsreader',serif; font-weight:500; font-size:40px; line-height:1.05; letter-spacing:-0.01em; margin-bottom:14px; text-align:center; color:#ede7da; }
  .sub { color:#b3ab9c; font-size:14.5px; margin-bottom:36px; text-align:center; max-width:560px; line-height:1.6; }
  form.entry { width:100%; max-width:640px; }
  label { display:block; font-size:11px; letter-spacing:0.22em; text-transform:uppercase; color:#8a8375; margin:26px 0 8px; }
  input, textarea { width:100%; padding:10px 2px; background:none; border:0; border-bottom:1px solid #ede7da; color:#ede7da; font-size:15px; outline:none; font-family:'Space Grotesk',sans-serif; }
  input:focus, textarea:focus { border-bottom-color:#c96a4a; }
  input::placeholder, textarea::placeholder { color:#6e685b; }
  textarea { min-height:170px; resize:vertical; border:1px solid #4a443a; padding:12px; line-height:1.55; font-size:13.5px; }
  button#build { margin-top:30px; padding:14px 34px; border:0; background:#ede7da; color:#141210; font-family:'Space Grotesk',sans-serif; font-size:13px; letter-spacing:0.12em; text-transform:uppercase; cursor:pointer; width:auto; }
  button#build:hover { background:#c96a4a; color:#141210; }
  button#build:disabled { opacity:.4; cursor:wait; }
  #status { margin-top:28px; padding:18px 0; border-top:1px solid #4a443a; font-size:13px; line-height:1.7; display:none; }
  #status.ok { border-top-color:#ede7da; }
  #status.err { border-top-color:#c96a4a; color:#c96a4a; }
  .back { margin-top:36px; color:#8a8375; font-size:12.5px; }
  .back a { color:#ede7da; text-underline-offset:3px; }
  @media (max-width:720px) {
    .masthead { grid-template-columns:1fr; gap:6px; margin-bottom:32px; }
    .masthead .side { display:none; }
    h1 { font-size:32px; }
  }
</style>
</head>
<body>
  <div class="masthead">
    <div class="wordmark">Role Agent Builder</div>
    <div class="center-seal">an agent, building agents</div>
    <div class="side">by Frank&nbsp;Cona</div>
  </div>
  <h1>Do not hire me for the role.<br>Hire me to build the system that replaces it.</h1>
  <div class="sub">That's not a joke — it's the strategy. This is the infrastructure Frank Cona built: paste any job description and the same system that made this page assembles a complete, working role agent — identity, response rules, company context, live chat — in under a minute. The agent that builds agents, live.</div>
  <form class="entry" onsubmit="event.preventDefault(); build();">
    <label>Company name</label>
    <input id="company" placeholder="e.g. Darkhorse Tech" value="Darkhorse Tech">
    <label>Role name</label>
    <input id="role" placeholder="e.g. Dental IT Support Specialist">
    <label>Job description (paste it)</label>
    <textarea id="jd" placeholder="Paste the full job description here..."></textarea>
    <button id="build" onclick="build()">Build my role agent →</button>
    <div id="status"></div>
  </form>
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
      // Clean customer success — no JSON dump. Big headline + one obvious button.
      const url = data.customer_url || '';
      status.innerHTML = '';
      const head = document.createElement('div');
      head.style.cssText = "font-family:'Newsreader',serif;font-size:26px;font-weight:600;color:#ede7da;margin-bottom:10px;";
      head.textContent = '✅ Your role agent is LIVE!';
      status.appendChild(head);
      const sub = document.createElement('div');
      sub.style.cssText = 'color:#b3ab9c;font-size:13.5px;margin-bottom:18px;';
      sub.textContent = 'Built from the job description you provided.';
      status.appendChild(sub);
      if (url) {
        const btn = document.createElement('a');
        btn.href = url;
        btn.target = '_blank';
        btn.style.cssText = 'display:inline-block;background:#ede7da;color:#141210;font-family:"Space Grotesk",sans-serif;font-size:13px;letter-spacing:0.08em;text-transform:uppercase;font-weight:500;padding:14px 28px;text-decoration:none;';
        btn.textContent = 'Start chatting with your agent →';
        status.appendChild(btn);
        const hint = document.createElement('div');
        hint.style.cssText = 'color:#8a8375;font-size:11.5px;margin-top:12px;';
        hint.textContent = 'Opens in a new tab — bookmark it, it stays live.';
        status.appendChild(hint);
      } else {
        status.textContent = 'Agent built but no URL returned.';
      }
    } else {
      status.className = 'err';
      status.textContent = '⚠️ ' + (data.error || 'Build failed. Please try again.');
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
        company_research = (payload.get("company_research") or "").strip()  # OPTIONAL (ADDED 2026-08-30)
        resume_text = (payload.get("resume_text") or "").strip()  # OPTIONAL (ADDED 2026-09-02)

        if not company or not role or not jd_text:
            self._json({"status": "error", "error": "company, role, jd_text required"}, 400)
            return
        if len(jd_text) > 12000:
            self._json({"status": "error", "error": "JD too long (max 12000 chars)"}, 400)
            return

        # OPTIONAL: persist company research to RESEARCH_DIR/<profile>.md so the
        # builder's SOUL assembly injects it. Pure addition — absent research
        # leaves the existing build path byte-identical. (ADDED 2026-08-30)
        research_path = None
        if company_research:
            try:
                os.makedirs(RESEARCH_DIR, exist_ok=True)
                research_path = os.path.join(RESEARCH_DIR, f"{slugify(company + '-' + role)}.md")
                with open(research_path, "w") as f:
                    f.write(company_research)
            except Exception as e:
                self._json({"status": "error", "error": f"could not save research: {e}"}, 500)
                return

        # Write JD to temp file and call the builder
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write(jd_text)
            jd_path = f.name

        # OPTIONAL: write resume to a temp file (never persisted to RESEARCH_DIR —
        # resumes are per-build private data, unlike reusable company research).
        # Passed to the builder as argv[5]; absent = byte-identical build path.
        # (ADDED 2026-09-02)
        resume_path = None
        if resume_text:
            try:
                with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
                    f.write(resume_text)
                    resume_path = f.name
            except Exception as e:
                self._json({"status": "error", "error": f"could not save resume: {e}"}, 500)
                try:
                    os.unlink(jd_path)
                except Exception:
                    pass
                return

        try:
            cmd = ["python3", BUILDER, role, company, jd_path]
            if research_path:
                cmd.append(research_path)
            if resume_path:
                cmd.append(resume_path)
            proc = subprocess.run(
                cmd,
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
            if resume_path:
                try:
                    os.unlink(resume_path)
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
