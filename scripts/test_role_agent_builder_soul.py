#!/usr/bin/env python3
"""
Sandbox regression harness — role-agent-builder.py SOUL assembly.

Runs the REAL builder main() with every system side-effect stubbed into a temp
sandbox (no VPS, no /root, no hermes binary, no gateway, no Caddy), so the only
artifact produced is the generated SOUL.md. This proves the resume-injection
change (2026-09-02) is a PURE ADDITION:

  Case A  JD only                          -> SOUL hash must equal golden baseline
  Case B  JD + company research (argv4)    -> SOUL hash must equal golden baseline
  Case C  JD + research + resume (argv5)   -> SOUL == Case B + appended
                                              "CANDIDATE EXPERIENCE" section

Usage:
  python3 test_role_agent_builder_soul.py --baseline
      # print golden hashes for A and B against the CURRENT builder code
  python3 test_role_agent_builder_soul.py --verify-golden <golden.json>
      # assert A/B unchanged vs golden, then assert C is a pure append

Exit 0 = pass. Any regression = exit 1 with a message.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BUILDER = os.path.join(HERE, "role-agent-builder.py")

ROLE = "Senior Widget Analyst"
COMPANY = "Acme Testco"
JD_TEXT = (
    "We are hiring a Senior Widget Analyst to own widget telemetry at Acme Testco.\n"
    "Responsibilities: analyze widget streams, maintain the widget ledger, liaise "
    "with cross-functional widget teams, and drive widget reliability.\n"
    "Qualifications: 5+ years widget analysis, SQL, dashboard tooling, strong "
    "written communication.\n"
    "The role reports to the Director of Widget Operations and works daily in "
    "our ticketing system and widget observability stack.\n"
)
RESEARCH_TEXT = (
    "Acme Testco CEO Jane Doe (current, verified via Acme careers page 2026-08-30) "
    "emphasizes 'widget reliability is customer trust' as the operating principle. "
    "Leadership blog describes a culture of written-first decisions and "
    "automation-before-scale. The widget division mission is to cut mean time to "
    "widget resolution by half by 2027.\n"
)
RESUME_TEXT = (
    "Candidate: Alex Sample. 6 years as widget analyst at two companies. "
    "Built a widget telemetry dashboard used by 40-person ops team. Led the "
    "migration of the widget ledger from spreadsheets to SQL, cutting daily "
    "reconciliation from 2 hours to 15 minutes. Wrote the runbook for widget "
    "incident triage. B.S. in Data Systems.\n"
)

EXPECTED_SECTION_HEADER = "CANDIDATE EXPERIENCE"


class Stub:
    """Context-aware stand-in for subprocess.run so the builder's control flow
    behaves exactly as on the VPS without executing anything real."""

    @staticmethod
    def run(cmd, timeout=60):
        class R:
            returncode = 0
            stdout = ""
            stderr = ""

        if "ss -tln" in cmd:          # port scan: report the port is FREE
            r = R()
            r.returncode = 1
            return r
        if "profile delete" in cmd:   # would not happen (fresh profile dir)
            r = R()
            r.returncode = 0
            return r
        return R()                    # profile create / config set / gateway


def _load_builder():
    spec = importlib.util.spec_from_file_location("rab_under_test", BUILDER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _soul_hash(mod, argv, base_sandbox=None):
    """Run builder main() with stubbed side effects; return sha256 of SOUL.md.
    Each call uses a FRESH profile dir so the profile never pre-exists and the
    rebuild/delete path (real subprocess into /root) is never triggered."""
    sb = _build_sandbox()
    os.makedirs(sb["profiles"])
    os.makedirs(sb["research"])
    try:
        profile = mod.slugify(f"{COMPANY}-{ROLE}")
        profile_dir = os.path.join(sb["profiles"], profile)
        os.makedirs(profile_dir, exist_ok=True)  # stands in for `hermes profile create`

        mod.PROFILES_DIR = sb["profiles"]
        mod.RESEARCH_DIR = sb["research"]
        mod.HERMES = "/nonexistent/hermes"        # never invoked (run is stubbed)
        mod.run = Stub.run
        mod.existing_profiles = lambda: []        # never trigger real profile delete
        mod.time.sleep = lambda s: None           # no 12s gateway wait
        mod.urllib.request.urlopen = _raise_conn  # verification step fails -> "partial"

        old_argv = sys.argv
        sys.argv = ["role-agent-builder.py"] + argv
        try:
            mod.main()
        finally:
            sys.argv = old_argv

        soul_path = os.path.join(profile_dir, "SOUL.md")
        with open(soul_path, "rb") as f:
            data = f.read()  # read ONCE — second read at EOF returns b""
        return hashlib.sha256(data).hexdigest(), data.decode()
    finally:
        shutil.rmtree(sb["root"], ignore_errors=True)


def _raise_conn(*a, **k):
    raise ConnectionError("stubbed: no live gateway in sandbox")


def _write(path, text):
    with open(path, "w") as f:
        f.write(text)
    return path


def _build_sandbox():
    tmp = tempfile.mkdtemp(prefix="rab-soul-test-")
    return {
        "root": tmp,
        "profiles": os.path.join(tmp, "profiles"),
        "research": os.path.join(tmp, "research"),
    }


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1

    mode = sys.argv[1]
    mod = _load_builder()
    if mode == "--baseline":
        jd = _write(os.path.join(tempfile.gettempdir(), "rab-jd.md"), JD_TEXT)
        research = _write(os.path.join(tempfile.gettempdir(), "rab-research.md"), RESEARCH_TEXT)
        try:
            ha, _ = _soul_hash(mod, [ROLE, COMPANY, jd])
            hb, _ = _soul_hash(mod, [ROLE, COMPANY, jd, research])
            golden = {"A_jd_only": ha, "B_jd_plus_research": hb}
            print(json.dumps(golden, indent=2))
            return 0
        finally:
            os.unlink(jd)
            os.unlink(research)

        return 0

    if mode == "--verify-golden":
        golden_path = sys.argv[2]
        with open(golden_path) as f:
            golden = json.load(f)

        jd = _write(os.path.join(tempfile.gettempdir(), "rab-jd.md"), JD_TEXT)
        research = _write(os.path.join(tempfile.gettempdir(), "rab-research.md"), RESEARCH_TEXT)
        resume = _write(os.path.join(tempfile.gettempdir(), "rab-resume.md"), RESUME_TEXT)
        try:
            ha, soul_a = _soul_hash(mod, [ROLE, COMPANY, jd])
            hb, soul_b = _soul_hash(mod, [ROLE, COMPANY, jd, research])
            hc, soul_c = _soul_hash(
                mod, [ROLE, COMPANY, jd, research, resume]
            )
        finally:
            for p in (jd, research, resume):
                try:
                    os.unlink(p)
                except Exception:
                    pass

        assert ha == golden["A_jd_only"], (
            f"REGRESSION Case A: hash {ha} != golden {golden['A_jd_only']}"
        )
        assert hb == golden["B_jd_plus_research"], (
            f"REGRESSION Case B: hash {hb} != golden {golden['B_jd_plus_research']}"
        )
        assert EXPECTED_SECTION_HEADER in soul_c, (
            "Case C: CANDIDATE EXPERIENCE section missing from SOUL"
        )
        assert soul_c.startswith(soul_b), (
            "REGRESSION Case C: resume injection modified pre-existing SOUL "
            "bytes (expected pure append after Case B content)"
        )
        assert "Acme Testco" in soul_c and "widget" in soul_c
        print("PASS: A and B byte-identical to golden; C = B + CANDIDATE EXPERIENCE append")
        return 0

    print(f"unknown mode: {mode}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
