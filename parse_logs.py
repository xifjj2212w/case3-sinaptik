#!/usr/bin/env python3
"""Кейс 3: разбирает архив клиентских логов logs.zip.

Запуск:
    python analysis/parse_logs.py --src ".../db/logs.zip" --out aggregates

Пишет aggregates/log_users.csv (агрегаты по 787 пользователям) и
aggregates/logs_summary.json. Архив не распаковывается на диск: каждый
внутренний zip читается в память по одному.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = Path(r"C:\Users\kiruha\Downloads\Производственная практика 1  2026\кейс Синаптик\db\logs.zip")

ver_re = re.compile(r"Running on Os\.(\w+); OS version ([^;]+); App version ([^\s]+)")
reason_re = re.compile(r"reason=DisconnectReason\.(\w+)")
tag_err_re = re.compile(r"\[([^\]]+)\]\s+main\s+.*?\[E\]\s+(.*)")
etype_re = re.compile(r"ErrorType:\s*(\S+)")
vpn_err_re = re.compile(r"\[Error\]\s+(.*)")


def norm(s: str) -> str:
    s = re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27,}", "<uuid>", s, flags=re.I)
    s = re.sub(r"\d+", "<n>", s)
    return s[:160]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC)
    ap.add_argument("--out", type=Path, default=ROOT / "aggregates")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    users: dict[str, dict] = {}
    g_reasons, g_os, g_ver = Counter(), Counter(), Counter()
    g_tags, g_etypes, g_vpn = Counter(), Counter(), Counter()

    z = zipfile.ZipFile(args.src)
    entries = [n for n in z.namelist() if n.endswith(".zip")]
    for i, entry in enumerate(entries, 1):
        uid = entry.split("/")[1]
        u = users.setdefault(uid, {
            "user_id": uid, "logs": 0, "os": "", "versions": set(),
            "reasons": Counter(), "errors": 0, "err_tags": Counter(),
            "err_types": Counter(), "vpn_errors": 0, "vpn_msgs": Counter(),
        })
        try:
            iz = zipfile.ZipFile(io.BytesIO(z.read(entry)))
        except zipfile.BadZipFile:
            continue
        for f in iz.namelist():
            low = f.lower()
            try:
                raw = iz.read(f)
            except Exception:
                continue
            if low.endswith(".log"):
                u["logs"] += 1
                for ln in raw.decode("utf-8", "replace").splitlines():
                    m = ver_re.search(ln)
                    if m:
                        u["os"] = m.group(1)
                        g_os[m.group(1)] += 1
                        u["versions"].add(m.group(3))
                        g_ver[m.group(3)] += 1
                    for r in reason_re.findall(ln):
                        u["reasons"][r] += 1
                        g_reasons[r] += 1
                    m = tag_err_re.search(ln)
                    if m:
                        u["errors"] += 1
                        tag = m.group(1).strip()
                        u["err_tags"][tag] += 1
                        g_tags[tag] += 1
                    m = etype_re.search(ln)
                    if m:
                        u["err_types"][m.group(1)] += 1
                        g_etypes[m.group(1)] += 1
            elif low == "vpn_error_log.txt":
                for ln in raw.decode("utf-8", "replace").splitlines():
                    m = vpn_err_re.search(ln)
                    if m:
                        u["vpn_errors"] += 1
                        msg = norm(m.group(1).strip())
                        u["vpn_msgs"][msg] += 1
                        g_vpn[msg] += 1
        if i % 100 == 0:
            print(f"{i}/{len(entries)}", flush=True)

    with (args.out / "log_users.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["user_id", "log_files", "os", "versions", "first_date", "last_date", "days",
                    "disconnect_total", "traffic_limit", "time_limit", "other_limit",
                    "errors", "top_error_tag", "vpn_errors", "top_vpn_error"])
        for u in users.values():
            r = u["reasons"]
            w.writerow([
                u["user_id"], u["logs"], u["os"], "|".join(sorted(u["versions"])), "", "", "",
                sum(r.values()), r.get("trafficLimitReached", 0), r.get("timeLimitReached", 0),
                sum(v for k, v in r.items() if k not in ("trafficLimitReached", "timeLimitReached")),
                u["errors"], u["err_tags"].most_common(1)[0][0] if u["err_tags"] else "",
                u["vpn_errors"], u["vpn_msgs"].most_common(1)[0][0] if u["vpn_msgs"] else "",
            ])

    summary = {
        "users": len(users),
        "log_files": sum(u["logs"] for u in users.values()),
        "disconnect_reasons": dict(g_reasons),
        "os": dict(g_os),
        "app_versions": dict(g_ver.most_common(15)),
        "error_tags": dict(g_tags.most_common(15)),
        "error_types": dict(g_etypes.most_common(10)),
        "vpn_error_messages": dict(g_vpn.most_common(12)),
        "users_with_traffic_limit": sum(1 for u in users.values() if u["reasons"].get("trafficLimitReached")),
        "users_with_time_limit": sum(1 for u in users.values() if u["reasons"].get("timeLimitReached")),
        "users_with_errors": sum(1 for u in users.values() if u["errors"]),
        "users_with_vpn_errors": sum(1 for u in users.values() if u["vpn_errors"]),
    }
    (args.out / "logs_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
