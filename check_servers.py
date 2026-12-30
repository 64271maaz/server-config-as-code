#!/usr/bin/env python3
"""Check kathavan servers against BASELINE.md (version 3).

Run from the task 3 folder:  python check_servers.py snapshots
"""
import collections
import json
import os
import re
import sys

SNAP = sys.argv[1] if len(sys.argv) > 1 else "snapshots"
SERVERS = ["api-01", "api-02", "web-01"]
ROLE = {"api-01": "api", "api-02": "api", "web-01": "web"}

# BASELINE section 1 (every server)
PACKAGES = {
    "openssh-server": "1:8.9p1-3ubuntu0.11",
    "openssl": "3.0.2-0ubuntu1.19",
    "chrony": "4.2-2ubuntu2",
    "unattended-upgrades": "2.8ubuntu1",
    "prometheus-node-exporter": "1.3.1-1ubuntu0.22.04.2",
    "rsyslog": "8.2112.0-2ubuntu2.2",
    "curl": "7.81.0-1ubuntu1.20",
}
FORBIDDEN = ["telnetd", "rsh-server"]
SERVICES = ["ssh", "cron", "rsyslog", "chrony", "unattended-upgrades", "prometheus-node-exporter"]
SSHD_AUTH = {"PermitRootLogin": "no", "PasswordAuthentication": "no",
             "PubkeyAuthentication": "yes", "MaxAuthTries": "3"}
SSHD_SESSION = {"X11Forwarding": "no", "AllowTcpForwarding": "no",
                "ClientAliveInterval": "300", "ClientAliveCountMax": "2"}
SYSCTL = {"net.ipv4.tcp_syncookies": "1", "kernel.randomize_va_space": "2",
          "fs.file-max": "2097152", "net.ipv4.conf.all.accept_redirects": "0"}
ALLOWED_ACCOUNTS = {"ubuntu", "deploy", "nodeexp", "debasish", "lipsa", "farhan"}

# BASELINE section 2 (roles)
ROLE_PACKAGES = {
    "api": {"nginx": "1.18.0-6ubuntu14.5", "python3.10": "3.10.12-1~22.04.7"},
    "web": {"nginx": "1.18.0-6ubuntu14.5"},
}
ROLE_SERVICES = {"api": ["nginx", "kathavan-api"], "web": ["nginx"]}
APP_ENV = {
    "APP_ENV": "production", "LOG_LEVEL": "info",
    "DB_HOST": "db-primary.kathavan.internal",
    "CACHE_URL": "redis://cache-01.kathavan.internal:6379/0",
    "UPSTREAM_TIMEOUT_S": "10", "FEATURE_NEW_PLAYER": "true",
}
SECRET_KEYS = {"DB_PASSWORD", "JWT_SECRET"}  # managed outside this baseline
UNIT_LINES = [
    "User=kathavan", "Group=kathavan", "EnvironmentFile=/etc/kathavan/app.env",
    "ExecStart=/usr/bin/python3.10 -m kathavan_api --workers ${WEB_CONCURRENCY}",
]


def read(*parts):
    with open(os.path.join(SNAP, *parts), encoding="utf-8") as f:
        return f.read()


def content_lines(text):
    for line in text.splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            yield s


def two_column(text):
    """'name value' lines, such as packages.txt and services.txt."""
    out = {}
    for s in content_lines(text):
        parts = s.split(None, 1)
        if len(parts) == 2:
            out.setdefault(parts[0], parts[1].strip())
    return out


def sshd_values(text):
    """sshd uses the FIRST value of a keyword. Returns (first values, keywords given twice)."""
    values, counts = {}, collections.Counter()
    for s in content_lines(text):
        parts = s.split(None, 1)
        if len(parts) == 2:
            counts[parts[0]] += 1
            values.setdefault(parts[0], parts[1].strip())
    return values, [k for k, n in counts.items() if n > 1]


def kv_values(text):
    """KEY=VALUE lines, such as sysctl output and app.env."""
    out = {}
    for s in content_lines(text):
        if "=" in s:
            key, val = s.split("=", 1)
            out.setdefault(key.strip(), " ".join(val.split()))
    return out


def user_rows(text):
    rows = []
    for s in content_lines(text):
        if s.count(":") == 3:
            name, uid, groups, shell = s.split(":")
            rows.append({"name": name, "uid": int(uid), "groups": groups, "shell": shell})
    return rows


def check_server(name):
    role = ROLE[name]
    facts = json.loads(read(name, "facts.json"))
    pk = two_column(read(name, "packages.txt"))
    svc = two_column(read(name, "services.txt"))
    sshd, sshd_dupes = sshd_values(read(name, "sshd_config"))
    kv = kv_values(read(name, "sysctl.conf"))
    users = user_rows(read(name, "users.txt"))
    results = []

    def report(label, problems):
        results.append((label, "DIFFERENT" if problems else "OK", "; ".join(problems)))

    # 1 time zone
    report("1 time zone", [] if facts["timezone"] == "Etc/UTC" else [f"timezone {facts['timezone']}"])
    # 2 baseline packages
    report("2 package versions", [f"{p} {pk.get(p, 'missing')} (baseline {v})"
                                  for p, v in PACKAGES.items() if pk.get(p) != v])
    # 3 forbidden packages
    report("3 forbidden packages", [f"{p} installed" for p in FORBIDDEN if p in pk])
    # 4 services running
    report("4 services running", [f"{s} is {svc.get(s, 'not present')}"
                                  for s in SERVICES + ROLE_SERVICES[role] if svc.get(s) != "running"])
    # 5 sshd authentication, plus keywords given twice (the later line is ignored by sshd)
    report("5 sshd authentication",
           [f"{k} {sshd.get(k)} (baseline {v})" for k, v in SSHD_AUTH.items() if sshd.get(k) != v]
           + [f"{k} given twice" for k in sshd_dupes])
    # 6 sshd session
    report("6 sshd session", [f"{k} {sshd.get(k)} (baseline {v})"
                              for k, v in SSHD_SESSION.items() if sshd.get(k) != v])
    # 7 sysctl
    report("7 sysctl", [f"{k} {kv.get(k)} (baseline {v})" for k, v in SYSCTL.items() if kv.get(k) != v])
    # 8 accounts UID 998 and up
    svc_account = "kathavan" if role == "api" else None
    report("8 accounts", [f"{u['name']} (UID {u['uid']}, groups {u['groups']}) not in baseline"
                          for u in users
                          if u["uid"] >= 998 and u["name"] not in ALLOWED_ACCOUNTS
                          and u["name"] != svc_account])
    # 9 role packages
    report("9 role packages", [f"{p} {pk.get(p, 'missing')} (baseline {v})"
                               for p, v in ROLE_PACKAGES[role].items() if pk.get(p) != v])
    # 10 role service account and crontab
    problems = []
    if role == "api":
        kath = next((u for u in users if u["name"] == "kathavan"), None)
        if kath is None:
            problems.append("kathavan account missing")
        elif (kath["uid"], kath["shell"]) != (1100, "/usr/sbin/nologin"):
            problems.append(f"kathavan UID {kath['uid']} shell {kath['shell']}")
        problems += [f"crontab entry: {s}" for s in content_lines(read(name, "crontabs.txt"))]
    report("10 service account and crontab", problems)

    if role == "api":
        env = kv_values(read(name, "env", "app.env"))
        expected = dict(APP_ENV)
        expected["DB_POOL_SIZE"] = str(2 * facts["cpu_count"])         # 2 x vCPUs
        expected["WEB_CONCURRENCY"] = str(2 * facts["cpu_count"] + 1)  # 2 x vCPUs + 1
        report("11 app.env values", [f"{k} {env.get(k)} (expected {v})"
                                     for k, v in expected.items() if env.get(k) != v])
        report("12 app.env extra keys", [f"{k} not in baseline: needs decision"
                                         for k in env if k not in expected and k not in SECRET_KEYS])
        nginx = read(name, "files", "nginx", "kathavan.conf")
        m = re.search(r"proxy_read_timeout\s+(\d+)s;", nginx)
        problems = []
        if m is None or m.group(1) != "10":
            problems.append(f"proxy_read_timeout {m.group(1) + 's' if m else 'missing'} (baseline 10s)")
        if "UPSTREAM_TIMEOUTs" in nginx:
            problems.append("placeholder UPSTREAM_TIMEOUTs left in file")
        if env.get("UPSTREAM_TIMEOUT_S") != "10":
            problems.append(f"UPSTREAM_TIMEOUT_S {env.get('UPSTREAM_TIMEOUT_S')} (baseline 10)")
        report("13 nginx timeout", problems)
        unit = [line.strip() for line in read(name, "files", "systemd", "kathavan-api.service").splitlines()]
        report("14 systemd unit", [f"missing line: {l}" for l in UNIT_LINES if l not in unit])
    else:  # web
        nginx = read(name, "files", "nginx", "kathavan-web.conf")
        problems = []
        if "ssl_protocols TLSv1.2 TLSv1.3;" not in nginx:
            problems.append("ssl_protocols is not TLSv1.2 TLSv1.3")
        if "ssl_prefer_server_ciphers off;" not in nginx:
            problems.append("ssl_prefer_server_ciphers is not off")
        if "Strict-Transport-Security" not in nginx:
            problems.append("HSTS header missing")
        report("13 web TLS (approved 2026-11-12)", problems)
    return results


def main():
    totals = collections.Counter()
    for name in SERVERS:
        print(f"== {name} ({ROLE[name]})")
        for label, status, detail in check_server(name):
            totals[status] += 1
            print(f"  {status:9} {label}" + (f": {detail}" if detail else ""))
        print()
    print("Totals:", dict(totals))


if __name__ == "__main__":
    main()