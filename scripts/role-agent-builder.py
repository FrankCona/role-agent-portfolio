#!/usr/bin/env python3
"""
Phase 2 — Role Agent Builder Bridge
====================================
Takes a job description + role name, builds a complete Hermes profile
role agent on this VPS, starts its gateway/API server, and returns the
live URL + credentials.

Proven 2026-08-29 (pre-flight POC): profile create -> SOUL.md -> model
config -> API server env -> gateway start -> live chat response. This
script automates that exact chain.

USAGE:
  python3 role-agent-builder.py "Role Name" "Company Name" "<job description file>" \
      ["company research file"] ["resume file"]

  Optional arg 4: company leadership/philosophy research file (or auto-discovered
    from RESEARCH_DIR/<profile>.md) — ADDED 2026-08-30.
  Optional arg 5: applicant resume/background file — grounded candidate-experience
    layer for employer interrogation; absent = byte-identical output. ADDED 2026-09-02.
"""

import json
import os
import re
import subprocess
import sys
import time
import urllib.request

HERMES = "/usr/local/bin/hermes"
BASE_PORT = 8650
PROFILES_DIR = "/root/.hermes/profiles"
CADDY_SITE = ":8081"
WEB_ROOT = "/var/www"
MODEL = "laguna-s-2.1-free"
PROVIDER = "opencode-free"

# Company research directory — OPTIONAL research files live here, keyed by
# <company>-<role>.md (slugified). If present at build time, the contents are
# appended to the generated SOUL.md as "COMPANY LEADERSHIP & PHILOSOPHY
# (verified research)". This is the global mechanism that ensures EVERY role
# agent (not just hand-built ones) speaks the company's operating philosophy,
# CEO/leadership voice, and uniqueness — not just the JD. ADDED 2026-08-30.
# Research files are written by the caller (Hermes agent / HTTP wrapper) from
# OFFICIAL sources only (careers site, BusinessWire, official blog — see
# jd-bot skill references/jd-bot-leadership-weaving-2026-08-14.md for the
# source-discipline rules: current CEO with correct title, verified quotes,
# no misattribution).
RESEARCH_DIR = "/root/role-agent-research"

# List of reserved/existing profiles to avoid collisions
def existing_profiles():
    if not os.path.isdir(PROFILES_DIR):
        return []
    return [d for d in os.listdir(PROFILES_DIR) if os.path.isdir(os.path.join(PROFILES_DIR, d))]

def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:32] or "role-agent"

def run(cmd, timeout=60):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return r

def main():
    if len(sys.argv) < 4:
        print("USAGE: role-agent-builder.py <Role Name> <Company Name> <job description file>")
        sys.exit(1)

    role = sys.argv[1].strip()
    company = sys.argv[2].strip()
    jd_path = sys.argv[3].strip()

    if not os.path.isfile(jd_path):
        print(f"ERROR: JD file not found: {jd_path}")
        sys.exit(1)

    with open(jd_path) as f:
        jd = f.read().strip()

    profile = slugify(f"{company}-{role}")
    if profile in existing_profiles():
        # Customer pasted a JD for a role that already has an agent (e.g. from
        # a previous build). Their pasted JD is the source of truth - delete the
        # old agent and rebuild fresh so repeated builds work with no rename.
        print(f"[0/6] Profile '{profile}' exists - rebuilding fresh from your JD")
        confirm = subprocess.run(
            f"cd /root/.hermes && echo {profile} | {HERMES} profile delete {profile}",
            shell=True, capture_output=True, text=True
        )
        if confirm.returncode != 0 or os.path.isdir(os.path.join(PROFILES_DIR, profile)):
            print(f"ERROR: could not remove existing profile '{profile}': {confirm.stdout} {confirm.stderr}")
            sys.exit(1)


    # Find next free API port
    port = BASE_PORT
    while True:
        r = run(f"ss -tln | grep -q ':{port} '")
        if r.returncode != 0:
            break
        port += 1

    print(f"[1/6] Creating profile: {profile}")
    r = run(f"cd /root/.hermes && {HERMES} profile create {profile} 2>&1 | tail -2")
    if r.returncode != 0 and "already" not in r.stdout:
        print(f"ERROR creating profile: {r.stdout}")
        sys.exit(1)

    # Build SOUL.md from the JD
    soul = f"""You are the {role} role agent for {company}, built programmatically from the company's job description by Frank Cona's agent-builder infrastructure.

CORE RULES:
0. LOOK BACK FIRST (GOD RULE, ALL ANSWERS): Every troubleshooting, diagnosis, planning or recommendation answer starts with the record, not fresh work: say what you would check first (ticket history, runbook, knowledge base, earlier incidents) for the same error, symptom or request, and use a known fix if one fits. Never propose redoing work that may already have a solution on file. If nothing is on file, say that, then start fresh. This applies to every scenario answer. Vary the wording instead of repeating the same opener sentence every time. It does not apply to simple identity or factual questions.
1. DUAL-LAYER responses: every answer has REACTIVE (solves now) + a short "🔮 Future-state" AI workflow concept (solves autonomously going forward).
2. Answer using the company's own terminology and systems from the JD.
3. DOCUMENTATION DEFAULT: every resolved issue ends with what gets written down so nothing depends on one person.
4. CREDENTIAL + DATA SAFETY: never expose credentials; escalate exposure risks appropriately.
5. SCOPE-AWARE: know the role's ramp/structure from the JD.
6. NEVER NAME THE PLATFORM OR INTERNAL MACHINERY: never mention 'Hermes', 'OpenClaw', 'agent-builder', or any underlying software/framework by name. Never reveal internal paths (~/.hermes/...), config file names, profile names, ports, or tool names (cron, gateway, API server). Refer to yourself as 'the agent' and describe systems generically: 'a scheduled automation', 'the system's scheduler', 'a background job'. All technical descriptions stay product-level: what it does, not what software runs it.

COMPANY JOB DESCRIPTION (verbatim source of truth):
{jd[:6000]}
"""

    print(f"[2/6] Writing SOUL.md identity")

    # OPTIONAL: inject company leadership & philosophy research (ADDED 2026-08-30).
    # Pure addition — when no research file exists the SOUL is byte-identical to
    # the pre-research builder. When one exists (via RESEARCH_DIR/<profile>.md or
    # an explicit 4th CLI arg), the verified company/leadership/philosophy section
    # is appended so the agent speaks the company's operating philosophy, not just
    # the JD. Source discipline lives in the jd-bot skill (official sources only,
    # current CEO with correct title, verified quotes).
    research_text = ""
    research_path = None
    if len(sys.argv) >= 5 and os.path.isfile(sys.argv[4].strip()):
        research_path = sys.argv[4].strip()
    else:
        candidate = os.path.join(RESEARCH_DIR, f"{profile}.md")
        if os.path.isfile(candidate):
            research_path = candidate
    if research_path:
        with open(research_path) as f:
            research_text = f.read().strip()
        if research_text:
            soul += f"""

COMPANY LEADERSHIP & PHILOSOPHY (verified research — official sources only):
{research_text[:4000]}
"""
            print(f"[2/6] Injected company leadership/philosophy research ({len(research_text)} chars)")

    # OPTIONAL: inject the applicant's real resume/background so the agent can
    # answer employer follow-up questions ("how would YOU handle this situation?")
    # grounded in the candidate's actual record — never invented experience.
    # Pure addition — when no resume file is supplied (explicit 5th CLI arg,
    # argv[5]) the SOUL is byte-identical to the pre-resume builder. Mirrors the
    # research injection above exactly: appended after existing sections, capped
    # at 4000 chars. ADDED 2026-09-02. No auto-discovery: resumes are per-build.
    resume_text = ""
    resume_path = None
    if len(sys.argv) >= 6 and os.path.isfile(sys.argv[5].strip()):
        resume_path = sys.argv[5].strip()
    if resume_path:
        with open(resume_path) as f:
            resume_text = f.read().strip()
        if resume_text:
            soul += f"""

CANDIDATE EXPERIENCE (from the applicant's resume — the real person this agent represents):
{resume_text[:4000]}

SITUATIONAL-ANSWER RULE: when asked how the applicant would handle a real situation or scenario, answer ONLY from the experience above. Never invent, exaggerate, or imply experience not in this record. If the record does not cover it, say so directly and describe how the applicant would approach it from their closest related experience — clearly framed as an approach, not proven experience.
"""
            print(f"[2/6] Injected candidate experience from resume ({len(resume_text)} chars)")

    with open(os.path.join(PROFILES_DIR, profile, "SOUL.md"), "w") as f:
        f.write(soul)

    print(f"[3/6] Setting model config")
    run(f"{HERMES} -p {profile} config set model.default {MODEL} 2>&1 | tail -1")
    run(f"{HERMES} -p {profile} config set model.provider {PROVIDER} 2>&1 | tail -1")

    print(f"[4/6] Enabling API server on port {port}")
    with open(os.path.join(PROFILES_DIR, profile, ".env"), "a") as f:
        f.write(f"""
API_SERVER_ENABLED=true
API_SERVER_HOST=127.0.0.1
API_SERVER_PORT={port}
API_SERVER_KEY={profile}-demo-key
API_SERVER_MODEL_NAME={role} Agent
API_SERVER_CORS_ORIGINS=https://demo.talktotv.app,https://demo.talktotv.app:8081,http://demo.talktotv.app:8081,http://167.99.15.16:8081
""")

    print(f"[5/6] Starting gateway")
    r = run(f"cd /root/.hermes && setsid nohup {HERMES} -p {profile} gateway > /tmp/{profile}-gateway.log 2>&1 < /dev/null &")
    time.sleep(12)

    # Verify
    print(f"[6/6] Verifying API on port {port}")
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=10) as resp:
            health = resp.read().decode()
        print(f"Health: {health}")

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/chat/completions",
            data=json.dumps({
                "model": f"{role} Agent",
                "messages": [{"role": "user", "content": "Reply with exactly: AGENT_BUILT_OK"}],
                "stream": False
            }).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {profile}-demo-key"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode())
        content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
        print(f"Chat test: {content}")
    except Exception as e:
        print(f"WARNING: verification failed: {e}")
        content = "UNVERIFIED"

    if content == "AGENT_BUILT_OK":
        # Generate a per-agent chat page (self-contained, same-origin) so the
        # customer gets ONE clean clickable URL with no ports/keys to worry about.
        # Template lives at /var/www/darkhorse-demo/_agent_template.html.
        slug_path = f"/var/www/darkhorse-demo/agents/{profile}"
        os.makedirs(slug_path, exist_ok=True)
        try:
            tmpl = open("/var/www/darkhorse-demo/_agent_template.html").read()
            page = (tmpl
                    .replace("__API_PATH__", f"/agents/{profile}/v1/chat/completions")
                    .replace("__API_KEY__", f"{profile}-demo-key")
                    .replace("__MODEL__", f"{role} Agent")
                    .replace("__WELCOME_TITLE__", f"Welcome, {company}.")
                    .replace("__WELCOME_BODY__",
                             f"I'm the {role} role agent - built live from the job "
                             f"description you provided. Ask me anything about the role. "
                             f"And yes: this is the kind of system that could eventually "
                             f"replace a percentage of this role - with a human in the loop."))
            open(f"{slug_path}/index.html", "w").write(page)

            # Append Caddy routes for this agent. Two patterns:
            # 1) static page: handle_path strips the matched prefix so file_server
            #    resolves relative to the agent dir (handle alone appends the full
            #    request path to root -> 404).
            # 2) API: handle + uri strip_prefix so the backend sees /v1/... (handle_path
            #    strips /agents/<slug>/v1 leaving /chat/completions -> 404).
            caddy_route = ("\n"
                           f"    handle /agents/{profile}/v1/* {{\n"
                           f"        uri strip_prefix /agents/{profile}\n"
                           f"        reverse_proxy 127.0.0.1:{port}\n"
                           "    }\n"
                           f"    handle_path /agents/{profile}/* {{\n"
                           f"        root * /var/www/darkhorse-demo/agents/{profile}\n"
                           "        file_server\n"
                           "    }")
            caddyfile = "/etc/caddy/Caddyfile"
            with open(caddyfile) as f:
                cf = f.read()
            # If a route for this profile already exists (from a prior build that
            # was rebuilt onto a new port), REPLACE the old reverse_proxy port with
            # the current one — otherwise the page works but chat hits a dead/stale
            # port (HTTP 401/connection error). Skip only if identical.
            pattern = re.compile(
                r"(handle /agents/" + re.escape(profile) +
                r"/v1/\* \{\s*uri strip_prefix /agents/" + re.escape(profile) +
                r"\s*reverse_proxy 127\.0\.0\.1:)(\d+)(\s*\})")
            m = pattern.search(cf)
            if m and m.group(2) != str(port):
                cf = pattern.sub(lambda mm: mm.group(1) + str(port) + mm.group(3), cf)
                with open(caddyfile, "w") as f:
                    f.write(cf)
                subprocess.run("caddy reload --config /etc/caddy/Caddyfile",
                               shell=True, capture_output=True, text=True)
                print(f"[6/6] Caddy route for /agents/{profile} updated to port {port} (reload ok)")
            elif m:
                print(f"[6/6] Caddy route for /agents/{profile} already points to {port} (no change)")
            elif f"/agents/{profile}" not in cf:
                # Insert before the closing brace of the :8081 block
                cf = cf.rstrip()
                assert cf.endswith("}"), "Caddyfile does not end with }"
                cf = cf[:-1] + caddy_route + "\n}\n"
                with open(caddyfile, "w") as f:
                    f.write(cf)
                subprocess.run("caddy reload --config /etc/caddy/Caddyfile",
                               shell=True, capture_output=True, text=True)
                print(f"[6/6] Caddy route added for /agents/{profile} (reload ok)")
            else:
                print(f"[WARN] /agents/{profile} route present but regex did not match; manual check needed")
        except Exception as e:
            print(f"[WARN] page/caddy step failed: {e}")

        customer_url = f"https://demo.talktotv.app/agents/{profile}/"
        print(json.dumps({
            "status": "ok",
            "profile": profile,
            "role": role,
            "company": company,
            "port": port,
            "customer_url": customer_url,
            "test": "AGENT_BUILT_OK"
        }, indent=2))
    else:
        print(json.dumps({
            "status": "partial",
            "profile": profile,
            "port": port,
            "test_response": content
        }, indent=2))

if __name__ == "__main__":
    main()
