# The gate said HOLD

1. Read the reasons. Blocking drift first, then error budget, then the restore drill.
2. Exposure or security drift: treat as an incident. Re-apply, then check access logs for the open window.
3. Reliability drift during a page: re-apply, watch the 5-minute burn rate fall below 14.4x.
4. Stale restore: restore the latest backup into a scratch environment, check row counts, record the date.
5. If the hand-edit was right, change the code to match it. Do not leave git and the cloud different.
