# SPEC — Resume/Candidate-Experience Injection into Role Agent Builder

**Date:** 2026-09-02
**Author:** Hermes (senior-dev protocol, per Frank directive)
**Status:** Approved for local implementation. VPS deploy gated (separate approval).
**Scope:** `scripts/role-agent-builder.py` + `scripts/role-agent-builder-http.py`
**Change class:** PURE ADDITION — no existing byte path altered.

---

## 1. Why

Frank's original Role Agent intent (confirmed this session): the employer can
interrogate the agent — including "how would YOU handle this situation?" — and
the answer must be grounded in the applicant's **real resume experience**, never
invented. That layer was present in the hand-built original but missing from the
automated builder's SOUL generation.

This change restores it as an **optional input**, exactly mirroring the proven
company-research injection (ADDED 2026-08-30, byte-identical-when-absent,
regression-tested).

## 2. Non-negotiable constraints (Frank, verbatim intent)

- **Zero regression.** No upstream or downstream change to any bot's processing
  logic or responses.
- Existing architecture **untouched** — laser-focused diff only.
- No creative refactors. No ad hoc. Follow the existing injection pattern.

## 3. Design

### 3.1 Invocation contract (unchanged for existing callers)

```
python3 role-agent-builder.py <Role> <Company> <JD file> [research file] [resume file]
```

- argv[1..3]: unchanged (required).
- argv[4]: optional research file (existing, 2026-08-30) OR auto-discovery via
  `RESEARCH_DIR/<profile>.md` (existing).
- argv[5]: **NEW** — optional resume/candidate-experience file. Explicit only;
  no auto-discovery (resumes are per-build, never reused across profiles).
- All existing callers that pass ≤4 args behave **byte-identically**.

### 3.2 SOUL assembly change (builder, ~line 146→148)

Insert ONE new optional block AFTER the research block, BEFORE the SOUL write.
Same shape as the research injection:

1. `resume_path` taken from `sys.argv[5]` **only if** `len(sys.argv) >= 6` and
   `os.path.isfile(sys.argv[5].strip())`.
2. If non-empty, append to `soul`:

```text

CANDIDATE EXPERIENCE (from the applicant's resume — the real person this agent represents):
{resume_text[:4000]}

SITUATIONAL-ANSWER RULE: when asked how the applicant would handle a real situation
or scenario, answer ONLY from the experience above. Never invent, exaggerate, or imply
experience not in this record. If the record does not cover it, say so directly and
describe how the applicant would approach it from their closest related experience —
clearly framed as an approach, not proven experience.
```

3. Cap `resume_text[:4000]` — identical to the research cap.
4. Log line mirrors research: `[2/6] Injected candidate experience from resume (N chars)`.

**Byte-identity proof:** when argv[5] absent, the block is skipped entirely and
the existing SOUL string is written unchanged → hash-equal to pre-change golden.

### 3.3 HTTP wrapper change (`role-agent-builder-http.py`)

- POST /build payload gains optional `resume_text` (string).
- When present: write to a **NamedTemporaryFile** (like `jd_path`), append path
  as argv[5] to the builder command, unlink in `finally`. **Never** persist to
  `RESEARCH_DIR` — resumes are per-build private data, unlike reusable company
  research.
- When absent: command construction identical to today (research append logic
  untouched).

## 4. Explicitly OUT of scope (no changes)

- Model config, provider, .env, API server, gateway, Caddy routes, page
  generation (`_agent_template.html`), verify/chat-test flow.
- `RESEARCH_DIR` mechanism and research auto-discovery.
- SOUL CORE RULES block (the 6 rules are NOT edited — the honesty constraint
  lives inside the injected section, active only when a resume is present).
- Gig copy, marketplace assets, DIY pack.

## 5. Regression plan (evidence, not assertion)

New harness `scripts/test_role_agent_builder_soul.py` runs the REAL builder
`main()` in a sandbox with system side effects stubbed (no /root, no hermes
binary, no gateway, no Caddy) and captures the generated SOUL.md.

| Case | Inputs | Assertion |
|------|--------|-----------|
| A | JD only | sha256 == golden baseline (pre-change) |
| B | JD + research | sha256 == golden baseline (pre-change) |
| C | JD + research + resume | `CANDIDATE EXPERIENCE` present AND `soul_c.startswith(soul_b)` (pure append; pre-existing bytes untouched) |

Golden baseline (captured 2026-09-02 against unmodified builder):
- A_jd_only: `51699225a08682662b85028be20f9e231ccfcfd04bca5f4b0789d3abdeec41ff`
- B_jd_plus_research: `afbf7fd2a9100ec581eb104680b380fc5933ad199e2cd128786b0e5a2b325cac`

## 6. Verification commands

```bash
cd /home/ubuntu/projects/role-agent-portfolio/scripts
python3 test_role_agent_builder_soul.py --baseline          # regenerate golden (pre-change only)
python3 test_role_agent_builder_soul.py --verify-golden role-agent-builder-soul-golden.json
```

## 7. Deploy (separate approval — NOT part of this change)

VPS: copy updated `role-agent-builder.py` + `role-agent-builder-http.py` to the
VPS paths (`/root/role-agent-builder.py`, service location for the HTTP wrapper),
restart the HTTP service, then one real smoke build. Requires Frank's explicit
approval (push/deploy gate).
