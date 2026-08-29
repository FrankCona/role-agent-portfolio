# Template: Credential Hygiene & AI Spend Review

## When to Use
Standing responsibilities of the role: "Manage credential hygiene," "Track AI spending," "Maintain records of where client data goes."

## Credential Hygiene Checklist
- [ ] All secrets stored in protected env files (never in docs/repos/chat)
- [ ] File permissions restricted (e.g., chmod 600)
- [ ] No credentials in logs, screenshots, or documentation
- [ ] Rotation schedule documented (tokens, keys, service accounts)
- [ ] Least-privilege access: only what the automation needs
- [ ] Audit trail: who/what has access and why
- [ ] Access revoked when no longer needed

## AI Spend Tracking
- [ ] Monthly AI tool/service spend recorded per tool
- [ ] Cost per automation workflow documented (if measurable)
- [ ] Anomaly threshold set (spend spike = investigate)
- [ ] Free-tier vs paid usage reviewed for optimization

## Client Data Flow Record
For every system that touches client data:
- What data flows in?
- Where does it go (which systems)?
- Who/what can access it?
- How is it protected (HIPAA framing)?
- What's the retention/cleanup?
- What would an auditor ask, and is the answer documented?

## Escalation
- Any client-data exposure risk, credential leak, or HIPAA question → **escalate immediately to owner/Director of IT**. Never guess, never hide, never "fix quietly."
