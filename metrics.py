#!/usr/bin/env python3
"""Кейс 3: считает метрики гипотез и складывает их в aggregates/.

Запуск:
    python analysis/metrics.py --db "%TEMP%/case3.duckdb" --out aggregates

Ожидает, что build_db.py уже собрал базу, а parse_logs.py положил
aggregates/log_users.csv (иначе блок про лимиты будет пропущен).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = Path(r"C:\Users\kiruha\AppData\Local\Temp\gigatool\case3\case3.duckdb")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--out", type=Path, default=ROOT / "aggregates")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(args.db), read_only=True)

    def save(name: str, sql: str) -> None:
        df = con.execute(sql).df()
        df.to_csv(args.out / f"{name}.csv", index=False, encoding="utf-8")
        print(name, len(df), flush=True)

    save("funnel", """
        WITH o AS (SELECT user_id, count(*) FILTER (WHERE status='paid') paid FROM orders GROUP BY 1)
        SELECT 'Зарегистрировались' step, (SELECT count(*) FROM users) users
        UNION ALL SELECT 'Совершили заказ', count(*) FROM o
        UNION ALL SELECT 'Оплатили хотя бы раз', count(*) FILTER (WHERE paid>0) FROM o
        UNION ALL SELECT 'Оплатили без триала', (SELECT count(DISTINCT user_id) FROM orders WHERE status='paid' AND trial='f')
    """)

    save("cohorts", """
        WITH p AS (SELECT user_id, min(CAST(created_at AS TIMESTAMP)) fp
                   FROM orders WHERE status='paid' AND trial='f' GROUP BY 1)
        SELECT substr(CAST(u.created_at AS VARCHAR),1,7) cohort, count(*) users,
               count(*) FILTER (WHERE p.user_id IS NOT NULL
                   AND date_diff('day', CAST(u.created_at AS TIMESTAMP), p.fp)<=30) paid30,
               round(100.0*count(*) FILTER (WHERE p.user_id IS NOT NULL
                   AND date_diff('day', CAST(u.created_at AS TIMESTAMP), p.fp)<=30)/count(*),2) pct30
        FROM users u LEFT JOIN p ON p.user_id=u.id
        WHERE CAST(u.created_at AS TIMESTAMP) >= TIMESTAMP '2026-01-01'
          AND CAST(u.created_at AS TIMESTAMP) < TIMESTAMP '2026-09-01'
        GROUP BY 1 ORDER BY 1
    """)

    save("days_to_pay", """
        WITH p AS (SELECT user_id, min(CAST(created_at AS TIMESTAMP)) fp
                   FROM orders WHERE status='paid' AND trial='f' GROUP BY 1),
             t AS (SELECT DISTINCT user_id FROM orders WHERE trial='t'),
             r AS (SELECT p.user_id, date_diff('day', CAST(u.created_at AS TIMESTAMP), fp) dg,
                          CASE WHEN t.user_id IS NULL THEN 'direct' ELSE 'via_trial' END grp
                   FROM p JOIN users u ON u.id=p.user_id LEFT JOIN t ON t.user_id=p.user_id)
        SELECT grp,
               count(*) FILTER (WHERE dg<=0) d0,
               count(*) FILTER (WHERE dg BETWEEN 1 AND 3) d1_3,
               count(*) FILTER (WHERE dg BETWEEN 4 AND 7) d4_7,
               count(*) FILTER (WHERE dg BETWEEN 8 AND 30) d8_30,
               count(*) FILTER (WHERE dg BETWEEN 31 AND 90) d31_90,
               count(*) FILTER (WHERE dg>90) d90p
        FROM r GROUP BY 1
    """)

    save("products", """
        SELECT o.product_id, p.name product, count(*) orders,
               count(*) FILTER (WHERE o.status='paid') paid_orders,
               round(100.0*count(*) FILTER (WHERE o.status='paid')/count(*),1) success_pct,
               round(sum(CASE WHEN o.status='paid' THEN CAST(o.amount AS DOUBLE) ELSE 0 END),0) revenue
        FROM orders o LEFT JOIN product p ON p.id=o.product_id
        WHERE o.trial='f' GROUP BY 1,2 ORDER BY revenue DESC
    """)

    save("providers", """
        SELECT provider_id, count(*) orders, count(*) FILTER (WHERE status='paid') paid,
               round(100.0*count(*) FILTER (WHERE status='paid')/count(*),1) success_pct
        FROM orders WHERE trial='f' GROUP BY 1 ORDER BY orders DESC
    """)

    save("monthly", """
        WITH u AS (SELECT substr(created_at,1,7) m, count(*) regs
                   FROM users WHERE created_at >= '2025-12' GROUP BY 1),
             o AS (SELECT substr(created_at,1,7) m, count(*) paid_orders,
                          sum(CAST(amount AS DOUBLE)) revenue
                   FROM orders WHERE status='paid' GROUP BY 1)
        SELECT u.m AS month_name, u.regs AS registrations, coalesce(o.paid_orders,0) AS paid_orders,
               round(coalesce(o.revenue,0),0) revenue
        FROM u LEFT JOIN o USING(m) ORDER BY u.m
    """)

    save("trials", """
        WITH t AS (SELECT user_id, count(*) orders,
                          count(*) FILTER (WHERE status='paid') paid_orders
                   FROM orders WHERE trial='t' GROUP BY 1),
             p AS (SELECT DISTINCT user_id FROM orders WHERE status='paid' AND trial='f')
        SELECT count(*) trial_users,
               sum(paid_orders) paid_trial_orders,
               count(*) FILTER (WHERE paid_orders>0) paid_trial_users,
               count(*) FILTER (WHERE orders>1) repeat_order_users,
               count(*) FILTER (WHERE paid_orders>1) repeat_paid_trial_users,
               count(*) FILTER (WHERE p.user_id IS NOT NULL) later_paid_users,
               round(100.0*count(*) FILTER (WHERE p.user_id IS NOT NULL)/count(*),1) to_paid_pct
        FROM t LEFT JOIN p USING(user_id)
    """)

    save("shared_cards", """
        WITH c AS (SELECT json_extract_string(card_info,'$.first6') f6,
                          json_extract_string(card_info,'$.last4') l4, user_id
                   FROM saved_payment_methods
                   WHERE f6 IS NOT NULL AND l4 IS NOT NULL),
             shared AS (SELECT f6,l4 FROM c GROUP BY 1,2 HAVING count(DISTINCT user_id)>1),
             acc AS (SELECT DISTINCT c.user_id FROM c JOIN shared USING(f6,l4)),
             t AS (SELECT DISTINCT user_id FROM orders WHERE trial='t'),
             p AS (SELECT DISTINCT user_id FROM orders WHERE status='paid' AND trial='f')
        SELECT count(*) accounts, count(*) FILTER (WHERE t.user_id IS NOT NULL) had_trial,
               count(*) FILTER (WHERE p.user_id IS NOT NULL) paid
        FROM acc LEFT JOIN t USING(user_id) LEFT JOIN p USING(user_id)
    """)

    # качество косвенных признаков
    summary = {}
    summary["users"] = con.execute("SELECT count(*) FROM users").fetchone()[0]
    summary["connections"] = con.execute("SELECT count(*) FROM connections").fetchone()[0]
    summary["connection_users"] = con.execute("SELECT count(DISTINCT user_id) FROM connections").fetchone()[0]
    summary["ads"] = con.execute("SELECT count(*) FROM adv_view_history").fetchone()[0]
    summary["ad_users"] = con.execute("SELECT count(DISTINCT user_id) FROM adv_view_history").fetchone()[0]
    summary["orders"] = con.execute("SELECT count(*) FROM orders").fetchone()[0]
    summary["revenue"] = float(con.execute("SELECT sum(CAST(amount AS DOUBLE)) FROM orders WHERE status='paid'").fetchone()[0])
    summary["paid_users"] = con.execute("SELECT count(DISTINCT user_id) FROM orders WHERE status='paid'").fetchone()[0]
    summary["paid_non_trial_users"] = con.execute("SELECT count(DISTINCT user_id) FROM orders WHERE status='paid' AND trial='f'").fetchone()[0]
    summary["failed_orders"] = con.execute("SELECT count(*) FROM orders WHERE status='failed'").fetchone()[0]
    summary["failed_amount"] = float(con.execute("SELECT sum(CAST(amount AS DOUBLE)) FROM orders WHERE status='failed'").fetchone()[0])
    summary["appmetrica_filled"] = con.execute(
        "SELECT count(*) FILTER (WHERE appmetrica_device_id NOT IN ('','\"\"')) FROM users").fetchone()[0]
    summary["top_device_users"] = con.execute("""
        SELECT max(u) FROM (SELECT count(DISTINCT user_id) u FROM devices
        WHERE device_identifier NOT IN ('','\"\"') GROUP BY device_identifier)
    """).fetchone()[0]
    summary["top_ip_users"] = con.execute("""
        SELECT max(u) FROM (SELECT count(DISTINCT user_id) u FROM sessions
        WHERE ip_address NOT IN ('','\"\"') GROUP BY ip_address)
    """).fetchone()[0]
    summary["active_lite_subs"] = con.execute(
        "SELECT count(*) FROM subscribe WHERE product_id='5' AND (disabled_at IS NULL OR disabled_at='')").fetchone()[0]
    summary["lite_subs"] = con.execute("SELECT count(*) FROM subscribe WHERE product_id='5'").fetchone()[0]

    # лимиты из логов, если агрегат уже собран
    log_users = args.out / "log_users.csv"
    if log_users.exists():
        con.execute(f"CREATE TEMP TABLE logu AS SELECT * FROM read_csv('{log_users.as_posix()}', header=true, all_varchar=true)")
        df = con.execute("""
            WITH a AS (SELECT user_id, count(*) ads FROM adv_view_history GROUP BY 1)
            SELECT CASE WHEN traffic_limit<>'0' AND time_limit<>'0' THEN 'both'
                        WHEN traffic_limit<>'0' THEN 'traffic'
                        WHEN time_limit<>'0' THEN 'time' ELSE 'none' END grp,
                   count(*) users, round(avg(coalesce(a.ads,0)),1) avg_ads,
                   median(coalesce(a.ads,0)) med_ads,
                   round(avg(CAST(errors AS DOUBLE)/CAST(log_files AS INT)),1) err_per_file
            FROM logu l LEFT JOIN a USING(user_id) GROUP BY 1 ORDER BY users DESC
        """).df()
        df.to_csv(args.out / "limits.csv", index=False, encoding="utf-8")
        summary["log_users"] = int(con.execute("SELECT count(*) FROM logu").fetchone()[0])
        summary["traffic_limit_users"] = int(con.execute("SELECT count(*) FROM logu WHERE traffic_limit<>'0'").fetchone()[0])
        summary["time_limit_users"] = int(con.execute("SELECT count(*) FROM logu WHERE time_limit<>'0'").fetchone()[0])

    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
