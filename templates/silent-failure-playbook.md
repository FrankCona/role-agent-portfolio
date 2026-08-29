# Template: Silent-Failure Diagnosis Playbook
**Purpose:** The Darkhorse PSA "will happily return zero rows, or every row, without throwing an error." This is the core troubleshooting template for this role.

## When to Use
Any report, automation, or workflow that returns a "successful" status but the expected outcome isn't there.

## Steps
1. **Don't trust the status.** A "success" marker means the script ran, not that it worked.
2. **Check the outcome, not the process.** Did the data actually change? Did the report actually get delivered? Is the count correct?
3. **Change one thing at a time.** Pick the single most likely failure point, fix it, re-run, verify.
4. **Validate against reality.** Cross-check with an independent source (DB query, API response, user confirmation).
5. **Write it down.** What was tried, what it proved, what the fix was — so the next person doesn't repeat the hunt.

## Common Silent-Failure Signatures (in this environment)
- PSA returns zero rows when data exists (empty-result masking)
- PSA returns every row (filter not applied — looks "full" but is wrong)
- Automation marked "successful" but no artifact produced
- Report delivered to wrong destination (silently)
- API call returns 200 but empty body
- Cron/automation never fired (missed schedule, no alert)

## Output Format
```
SILENT-FAILURE REPORT
- What should have happened:
- What actually happened:
- Evidence chain (what I checked):
- Root cause:
- Fix applied:
- Verification (independent check):
- Documentation updated:
```
