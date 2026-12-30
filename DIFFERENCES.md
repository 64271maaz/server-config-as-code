# Differences found on api-01, api-02 and web-01

Source: `check-result.txt`, produced by `check_servers.py` against BASELINE.md v3.
Totals: 30 OK, 9 DIFFERENT, 0 allowed, 1 needs decision.

| # | Server | Check | Finding | Status | Reason |
|---|---|---|---|---|---|
| 1 | api-01 | 5 sshd auth | `MaxAuthTries 6` (baseline 3) | To be repaired | No approved change in OPS-NOTES |
| 2 | api-01 | 6 sshd session | `X11Forwarding yes` (baseline no) | To be repaired | No approved change in OPS-NOTES |
| 3 | api-01 | 8 accounts | `sanjib` (UID 1104, sudo) present | To be repaired | Former employee, removal on 2026-10-31 was only for api-03, api-04, web-01, web-02 |
| 4 | api-01 | 12 app.env extra key | `SEARCH_CACHE_TTL_S=120` not in baseline | Needs decision | Not in baseline or OPS-NOTES. Team must decide |
| 5 | api-02 | 8 accounts | `sanjib` (UID 1104, sudo) present | To be repaired | Same as row 3 |
| 6 | api-02 | 10 service account and crontab | Feed-sync cron jobs in user `kathavan` (`*/15` sync, `30 2` prune) | To be repaired | api role has no crontab. Duplicates feed-01, so every episode imports twice |
| 7 | api-02 | 11 app.env values | `UPSTREAM_TIMEOUT_S=30` (baseline 10) | To be repaired | Diwali test (2026-10-20) on api-02 only, "revert after the sale". Sale ended 2026-11-03, not reverted |
| 8 | api-02 | 13 nginx timeout | `proxy_read_timeout 30s` (baseline 10s) | To be repaired | Same test change as row 7 |
| 9 | web-01 | 7 sysctl | `net.ipv4.tcp_syncookies 0` (baseline 1) | To be repaired | No approved change in OPS-NOTES |

## Checked and OK (not differences)

- web-01 TLS settings match the change approved on 2026-11-12 (all web servers).
- `FEATURE_NEW_PLAYER=true` on api servers is approved (2026-11-20).
- `sanjib` is absent on web-01 (removed 2026-10-31, as the note says).
- `ip_local_port_range` on web-01 differs from api, but the baseline applies that key to the api role only.

## Allowed differences

None. The only allowed difference in BASELINE section 3 is `AllowTcpForwarding yes` on bastion-01, which is out of scope for this task.

## Notes for the reviewer

- Script checks 14 items. Checks 1 to 10 come from BASELINE section 1 and 2, checks 11 to 13 from role and app settings, and check 13 (web) from the TLS note.
- Script sshd parsing takes the first value of each keyword and flags keywords that appear twice.
- Manual review first matched 8 of 9 findings. The 9th (feed cron on api-02) was found only by the script, after checking the crontab file.