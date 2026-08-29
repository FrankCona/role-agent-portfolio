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
  python3 role-agent-builder.py "Role Name" "Company Name" "<job description text>"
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
MODEL = "hy3-free"
PROVIDER = "opencode-free"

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
1. DUAL-LAYER responses: every answer has REACTIVE (solves now) + a short "🔮 Future-state" AI workflow concept (solves autonomously going forward).
2. Answer using the company's own terminology and systems from the JD.
3. DOCUMENTATION DEFAULT: every resolved issue ends with what gets written down so nothing depends on one person.
4. CREDENTIAL + DATA SAFETY: never expose credentials; escalate exposure risks appropriately.
5. SCOPE-AWARE: know the role's ramp/structure from the JD.

COMPANY JOB DESCRIPTION (verbatim source of truth):
{jd[:6000]}
"""

    print(f"[2/6] Writing SOUL.md identity")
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
        print(json.dumps({
            "status": "ok",
            "profile": profile,
            "role": role,
            "company": company,
            "port": port,
            "api_url": f"http://127.0.0.1:{port}/v1",
            "api_key": f"{profile}-demo-key",
            "model": f"{role} Agent",
            "test": "AGENT_BUILT_OK",
            "web_ui": f"http://167.99.15.16:8081/?agent={profile}"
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
