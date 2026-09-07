# Spec: Record-Anchored, No-Lived-Example Role Agents (2026-09-07 milestone)

Status: DEPLOYED to builder + template + Infinx live agent. Other live agents deferred (kanban t_54946b7b).

## The milestone (Frank's words)
Frank on the Infinx "Pressure-test judgment" answer: "this is the best output I've ever seen. It's objective. It's simple. It's no fluff. This is a milestone."

## What changed

### 1. CONNECTED WITHOUT WELDING (record anchor)
Judgment/approach answers MAY open with ONE thin, non-causal record anchor naming a resume theme as context, e.g. "consistent with a record of KPI-driven enterprise account ownership and root cause analysis." NEVER causal welds ("because at Ryder", "sharpened while managing the Xerox account"). Bullets stay METHOD ONLY. Honest-gap line still carries the thin evidence sentence.

### 2. EXAMPLE FRAMING (no lived experience skim)
Company-specific situations from research MUST be framed as generic illustrations, never as lived experience. Approved: "In a platform transition (for example, Glidian to Infinx), be straight about what changes and what does not." Banned: "During the Glidian-to-Infinx transition, Frank..." or any subjectless/possessive construction that skims as first-person. Applies to acquisition/migration/product-change context from research.

### 3. Employer demo button set (final 6)
Removed: "Ask a real situation" (redundant, hiring manager can type); "See how it strengthens the role" (implies employer gap); "What would Frank focus on improving in the first 30 days?" (implies employer problem). Softened: "fix first" to "prioritize"; "How could this agent support" to "Where might this agent support". CTA: "Try the demo (click any below):" with subtle .wl-sub CSS. Welcome shows single "Pressure-test judgment. See how {First} would prioritize." bullet.

## Deployed state (all verified read-back)
- VPS builder /root/role-agent-builder.py: patched 5 edits, py_compile OK, backup role-agent-builder.py.pre-milestone-20260907-2336 (md5-verified).
- Template /var/www/darkhorse-demo/_agent_template.html: .wl-sub CSS added, backup _agent_template.html.pre-milestone-20260907-2336 (md5-verified).
- Infinx live agent: SOUL patched, gateway reloaded, page regenerated, live API answer verified (record anchor + example framing + honest gap).

## Propagation remaining (deferred by Frank)
EXISTING published agents (NGL, PlanIt Geo, Typeform, REsimpli, 8AM, TalkSpace, EVO, Dutchie, Darkhorse, others): each needs SOUL rule patch + index.html regeneration + profile gateway restart. Each profile SOUL must stay under 20K chars (load-cap truncation landmine, verified 2026-09-07 on Infinx).