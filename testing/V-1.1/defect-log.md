# Bug Log (V-1.1)

The Status column in `test-cases.xlsx` keeps the result of the first run (2026-12-15: 109 Pass, 2 Fail, 1 Blocked).
This log records what happened to the failures afterwards.

| Bug | Test case | Found | Expected | Actual | Cause | Fix | Retest |
|---|---|---|---|---|---|---|---|
| BUG-01 | TC-T-08-08 | 2026-12-15 | HTTP 403 when an attendee opens admin URLs | HTTP 302 to the admin login page | Django admin redirects any non-staff user | Commit `ff20a66` | Pass, 2026-12-15 |
| BUG-02 | TC-T-12-05 | 2026-12-15 | HTTP 403 when an organizer calls the approval action | HTTP 302; nothing changed | Same as BUG-01 | Commit `ff20a66` | Pass, 2026-12-15 |
| BUG-03 | None (found comparing D-ACT-01 with code) | 2026-12-15 | Rejected organizer is notified | No notification | Admin action only changed the status | Commit `51912f0` | Pass, 2026-12-15 |
| BUG-04 | None (found comparing FR-16 with code) | 2026-12-15 | Admin sees sold, remaining, revenue, check-ins | Admin had only a CSV export | Dashboard built for organizers only | Commit `51912f0` | Pass, 2026-12-15 |

Retest: `manage.py test`, 134 tests after BUG-01 and BUG-02, 136 after BUG-03 and BUG-04, all passed.

Severity: all low. For BUG-01 and BUG-02 access was already refused; only the response code broke PRD QA edge case 6.
