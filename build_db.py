#!/usr/bin/env python3
"""Кейс 3: собирает DuckDB из CSV-дампа сервиса.

По умолчанию читает исходную папку db рядом с заданием, но путь можно задать:
    python analysis/build_db.py --src "D:/кейс Синаптик/db" --db "%TEMP%/case3.duckdb"

Скрипт не меняет исходные файлы: только читает CSV и создаёт один файл БД.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import duckdb

DEFAULT_SRC = Path(r"C:\Users\kiruha\Downloads\Производственная практика 1  2026\кейс Синаптик\db")
DEFAULT_DB = Path(r"C:\Users\kiruha\AppData\Local\Temp\gigatool\case3\case3.duckdb")

TABLES = {
    "users": ("users.csv", [
        "id","name","email","password","is_verified","created_at","updated_at","deleted_at",
        "logout_at","trial_used_at","remna_id","remna_short_id","referrer_user_id","referal_balance",
        "role","referral_config_id","dashamail_id","segment_id","ga4_client_id","is_was_guest",
        "beta_tester","appmetrica_device_id","appmetrica_profile_id"]),
    "devices": ("devices.csv", [
        "id","user_id","device_identifier","device_name","client_type","os","last_seen","in_sub",
        "brand","fcm_push_token","hms_push_token","push_tokens_updated_at"]),
    "sessions": ("sessions.csv", [
        "id","user_id","device_id","created_at","last_accessed_at","revoked_at","ip_address",
        "user_agent","expired_at"]),
    "orders": ("orders.csv", [
        "id","user_id","product_id","amount","status","created_at","updated_at","pre_payment",
        "trial","period_id","provider_id"]),
    "transactions": ("transactions.csv", [
        "id","order_id","amount","payment_link","status","raw_response_payment","created_at","updated_at"]),
    "subscribe": ("subscribe.csv", [
        "id","user_id","product_id","expired_time","created_at","order_id","disabled_at",
        "next_product_id","pre_payment","pre_payment_notification","next_period_id"]),
    "adv_view_history": ("adv_view_history.csv", ["id","user_id","created_at"]),
    "user_blocks": ("user_blocks.csv", ["id","user_id","block_start","block_end","block_reason","type"]),
    "product": ("product.csv", [
        "id","name","gradient_color","limit_id","image_url","tap_url","created_at","amount","currency"]),
    "product_periods": ("product_periods.csv", ["id","name","duration_months"]),
    "product_trial": ("product_trial.csv", [
        "id","product_id","amount","currency","duration","enabled","duration_days"]),
    "referral_history": ("referral_history.csv", [
        "id","referrer_id","referal_id","transaction_id","accrual","percentage","created_at"]),
    "referral_code_used": ("referral_code_used.csv", [
        "id","referal_user_id","referer_user_id","created_at"]),
    "saved_payment_methods": ("saved_payment_methods.csv", [
        "id","user_id","payment_method_id","disabled_at","created_at","updated_at","card_info","provider_id"]),
    "external_accounts": ("external_accounts.csv", [
        "id","account_id","service_name","user_id","created_at","raw_info"]),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = ap.parse_args()

    if not args.src.exists():
        raise SystemExit(f"нет папки с данными: {args.src}")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    if args.db.exists():
        args.db.unlink()

    con = duckdb.connect(str(args.db))
    con.execute("SET threads=4")
    con.execute("SET memory_limit='8GB'")
    con.execute(f"SET temp_directory='{args.db.parent.as_posix()}/tmp'")

    for name, (fname, cols) in TABLES.items():
        t = time.time()
        path = (args.src / fname).as_posix()
        names = "[" + ", ".join(f"'{c}'" for c in cols) + "]"
        con.execute(f"""
            CREATE OR REPLACE TABLE {name} AS
            SELECT * FROM read_csv('{path}', delim=';', header=false, names={names},
                                   all_varchar=true, quote='"', escape='"', sample_size=-1)
        """)
        n = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
        print(f"{name}: {n} rows, {time.time()-t:.1f}s", flush=True)

    files = sorted(args.src.glob("user_connection_logs_*.csv"))
    parts = [
        f"SELECT * FROM read_csv('{f.as_posix()}', delim=';', header=true, all_varchar=true)"
        for f in files
    ]
    con.execute("CREATE OR REPLACE TABLE connections AS " + " UNION ALL ".join(parts))
    con.execute("CREATE OR REPLACE TABLE connections AS SELECT id, user_id, node_id, subscribe_id, created_at FROM connections")
    print("connections:", con.execute("SELECT count(*) FROM connections").fetchone()[0])
    con.close()
    print("готово:", args.db)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
