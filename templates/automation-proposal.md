# Template: New Automation Proposal

## When to Use
A recurring manual task is identified as automatable (the role's core responsibility: "build new automation for recurring manual work").

## Proposal Format
```
AUTOMATION PROPOSAL
- Manual task being automated:
- How often it currently eats someone's afternoon:
- Proposed automation (tool/approach):
- Success criteria (how we know it works):
- Silent-failure risk (how it could break without announcing itself):
- Independent verification check:
- Documentation plan:
- Rollback / manual fallback:
```

## Screening Questions (borrowed from the JD's own philosophy)
1. Is this worth automating? (impact > novelty — the JD explicitly values "judgment about what is worth automating and prioritizing impact over novelty")
2. Does it recur? (one-off = don't automate)
3. Can it be verified independently? (if we can't tell it worked, it's a silent failure waiting to happen)
4. What breaks if it runs wrong? (client data exposure = escalate, don't guess)

## Example (Darkhorse-flavored)
```
AUTOMATION PROPOSAL
- Manual task: Compliance publishing cycle report compilation
- Frequency: Recurring, deadline-driven, cannot slip
- Proposed: Script that pulls from PSA + generates report, alert on anomaly
- Success criteria: Report generated + delivered on schedule, verified by independent DB count
- Silent-failure risk: PSA returns zero rows without error → report looks empty
- Independent check: Cross-query the source DB; compare row count
- Documentation: SOP + troubleshooting notes in the runbook
- Fallback: Manual compilation path retained until 3 consecutive verified runs
```
