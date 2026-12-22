# -*- coding: utf-8 -*-
"""项目6：合成模拟客户数据生成器（零真实客户数据，固定随机种子可复现）。

运行：python -X utf8 09_脚本与可复现环境/build_data.py
产出：03_数据与模拟资产/cs_ai_sim.db 与 csv/*.csv
"""
from __future__ import annotations

import csv
import json
import math
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(r"D:\SaaS个人项目\06_客户成功AI助手与订阅商业化")
DATA = ROOT / "03_数据与模拟资产"
CSV_DIR = DATA / "csv"
DB_PATH = DATA / "cs_ai_sim.db"

SEED = 20261222
EVAL_DATE = date(2026, 12, 21)   # 评估基准日（W12 结束）
WEEKS = 12
N_CUSTOMERS = 120
rng = random.Random(SEED)

PLAN_SPEC = {
    "Trial":      {"mrr": 0,     "seats": 3,   "credits": 50,    "api_quota": 0,     "price": 0},
    "Growth":     {"mrr": 1200,  "seats": 15,  "credits": 1000,  "api_quota": 0,     "price": 1200},
    "Scale":      {"mrr": 3800,  "seats": 50,  "credits": 4000,  "api_quota": 20000, "price": 3800},
    "Enterprise": {"mrr": 12000, "seats": 120, "credits": 20000, "api_quota": 200000,"price": 12000},
}
MODULES = ["知识检索", "工单自动化", "经营看板", "开放API"]
INDUSTRIES = ["制造业", "零售电商", "企业服务", "物流供应链", "金融保险", "医疗健康"]
CSMS = ["CSM-林", "CSM-陈", "CSM-周", "CSM-吴"]
TRIAL_TO_PAID_PRICE = ["Growth", "Scale"]


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    con.executescript("""
    PRAGMA foreign_keys = ON;
    CREATE TABLE customers (
        customer_id TEXT PRIMARY KEY, name TEXT, industry TEXT, plan TEXT,
        seats_purchased INTEGER, csm_owner TEXT, region TEXT,
        contract_start TEXT, renewal_date TEXT, nps_score INTEGER,
        phase TEXT, is_trial INTEGER, latent_health REAL
    );
    CREATE TABLE subscriptions (
        customer_id TEXT PRIMARY KEY, plan TEXT, mrr REAL, annual_contract INTEGER,
        seats INTEGER, monthly_credits INTEGER, api_quota INTEGER,
        billing_cycle TEXT, status TEXT, paywall_policy TEXT
    );
    CREATE TABLE weekly_usage (
        week_id TEXT, customer_id TEXT, active_seats INTEGER, sessions INTEGER,
        core_calls INTEGER, total_calls INTEGER, key_tasks_started INTEGER,
        key_tasks_done INTEGER, credits_used INTEGER, api_calls INTEGER,
        PRIMARY KEY (week_id, customer_id)
    );
    CREATE TABLE feature_usage (
        customer_id TEXT, module TEXT, weekly_calls INTEGER,
        PRIMARY KEY (customer_id, module)
    );
    CREATE TABLE tickets (
        ticket_id TEXT PRIMARY KEY, customer_id TEXT, created_date TEXT,
        priority TEXT, sentiment_score INTEGER, category TEXT,
        status TEXT, resolved_hours REAL, text_draft TEXT
    );
    CREATE TABLE credit_ledger (
        entry_id TEXT PRIMARY KEY, customer_id TEXT, ts TEXT, delta INTEGER,
        reason TEXT, balance_after INTEGER
    );
    CREATE TABLE billing_invoices (
        invoice_id TEXT PRIMARY KEY, customer_id TEXT, period TEXT,
        amount REAL, addon_credits INTEGER, status TEXT
    );
    CREATE TABLE outcomes (
        customer_id TEXT PRIMARY KEY, scenario TEXT,
        legacy_alerted INTEGER, ai_alerted INTEGER,
        baseline_renewed INTEGER, optimized_renewed INTEGER,
        baseline_expanded INTEGER, optimized_expanded INTEGER,
        expansion_mrr REAL, churn_label_baseline INTEGER,
        churn_label_optimized INTEGER, nps INTEGER, u_renew REAL, u_exp REAL, u_rescue REAL
    );
    CREATE TABLE health_scores (
        customer_id TEXT, week_id TEXT, d1_activity REAL, d2_adoption REAL,
        d3_task REAL, d4_sentiment_renewal REAL, total_score REAL, tier TEXT,
        trend_2w REAL, evidence_json TEXT,
        PRIMARY KEY (customer_id, week_id)
    );
    CREATE TABLE alerts (
        alert_id TEXT PRIMARY KEY, customer_id TEXT, rule_id TEXT,
        level TEXT, evidence TEXT, created_week TEXT, status TEXT
    );
    CREATE TABLE leads (
        lead_id TEXT PRIMARY KEY, customer_id TEXT, rule_id TEXT,
        lead_type TEXT, est_mrr_uplift REAL, confidence REAL, evidence TEXT,
        status TEXT
    );
    CREATE TABLE qbr_drafts (
        draft_id TEXT PRIMARY KEY, customer_id TEXT, period TEXT,
        headline TEXT, value_points TEXT, risk_points TEXT, next_steps TEXT,
        human_review_status TEXT
    );
    CREATE TABLE touchpoints (
        touchpoint_id TEXT PRIMARY KEY, customer_id TEXT, rule_id TEXT,
        trigger_type TEXT, ai_draft TEXT, csm_decision TEXT,
        csm_reason TEXT, channel TEXT, send_status TEXT, decided_at TEXT
    );
    """)
    return con


def score_week(row, days_to_renewal, neg_ticket_cnt, p0_open, tier_policy=True):
    """4 维健康度评分，返回 (d1,d2,d3,d4,total,tier,evidence)。"""
    seats = max(1, row["seats_purchased"])
    active_ratio = min(1.0, row["active_seats"] / seats)
    # D1 活跃度：席位活跃占比 60% + 访问频次 40%（15次/周为满额基准）
    freq = min(1.0, row["sessions"] / max(10, seats * 3))
    d1 = round(clamp(100 * (0.6 * active_ratio + 0.4 * freq)), 1)

    # D2 核心功能渗透：覆盖模块数 50% + 核心调用占比 50%
    core_ratio = row["core_calls"] / max(1, row["total_calls"])
    modules_used = row["modules_used"]
    d2 = round(clamp(100 * (0.5 * (modules_used / 3.0) + 0.5 * (core_ratio / 0.75))), 1)

    # D3 关键任务完成：完成率 80% + 任务量达成 20%
    done_rate = row["key_tasks_done"] / max(1, row["key_tasks_started"])
    vol = min(1.0, row["key_tasks_done"] / max(2, seats * 0.4))
    d3 = round(clamp(100 * (0.8 * done_rate + 0.2 * vol)), 1)

    # D4 工单情绪与到期风险：情绪基准 100，负面工单与 P0 扣分，到期临近扣分
    d4 = 100 - 22 * neg_ticket_cnt - (18 if p0_open else 0)
    # 到期临近仅作温和风险项，主触发交由 R-C02 规则处理，避免健康客户被一刀切压到低分
    if days_to_renewal <= 30:
        d4 -= 10
    elif days_to_renewal <= 60:
        d4 -= 6
    elif days_to_renewal <= 90:
        d4 -= 3
    d4 = round(clamp(d4), 1)

    total = round(0.30 * d1 + 0.30 * d2 + 0.25 * d3 + 0.15 * d4, 1)
    if total >= 80:
        tier = "健康"
    elif total >= 65:
        tier = "关注"
    elif total >= 50:
        tier = "风险"
    else:
        tier = "危急"
    evidence = {
        "active_seat_ratio": round(active_ratio, 3),
        "sessions": row["sessions"],
        "core_call_ratio": round(core_ratio, 3),
        "modules_used": modules_used,
        "task_done_rate": round(done_rate, 3),
        "neg_ticket_cnt": neg_ticket_cnt,
        "p0_open": int(p0_open),
        "days_to_renewal": days_to_renewal,
    }
    return d1, d2, d3, d4, total, tier, evidence


def build():
    con = init_db()
    customers, subs, weekly, features, tickets = [], [], [], [], []
    ledger, invoices, outcomes = [], [], []

    # 客户分层配额：健康/关注/风险/危急的潜在分布，保证评测集有足够正负样本
    latent_buckets = (
        ["high"] * 48 + ["mid"] * 42 + ["low"] * 30
    )
    rng.shuffle(latent_buckets)

    for i, bucket in enumerate(latent_buckets, start=1):
        cid = f"C{i:03d}"
        is_trial = i <= 24
        if is_trial:
            plan = "Trial"
            latent = {"high": 82, "mid": 66, "low": 48}[bucket] + rng.uniform(-4, 4)
            renewal = EVAL_DATE + timedelta(days=rng.randint(5, 14))
            contract_start = EVAL_DATE - timedelta(days=14)
            nps = None
            phase = "trial"
        else:
            plan = rng.choices(["Growth", "Scale", "Enterprise"], weights=[50, 35, 15])[0]
            latent = {"high": 86, "mid": 68, "low": 46}[bucket] + rng.uniform(-5, 5)
            renewal = EVAL_DATE + timedelta(days=rng.randint(5, 150))
            contract_start = renewal - timedelta(days=365)
            nps = rng.choices(range(0, 11),
                              weights=[0, 0, 0, 1, 1, 2, 3, 5, 10, 20, 25]
                              if bucket == "high" else
                              [0, 1, 1, 2, 3, 5, 7, 10, 15, 15, 10]
                              if bucket == "mid" else
                              [1, 2, 3, 4, 6, 8, 10, 12, 12, 8, 4])[0]
            phase = "active"

        spec = PLAN_SPEC[plan]
        seats = spec["seats"] if not is_trial else 3
        name = f"示例客户{i:03d}（{rng.choice(INDUSTRIES)}）"
        ind = name.split("（")[1].rstrip("）")
        csm = CSMS[(i - 1) % len(CSMS)]
        region = rng.choice(["华东", "华南", "华北", "西南"])
        row_c = dict(
            customer_id=cid, name=name, industry=ind, plan=plan,
            seats_purchased=seats, csm_owner=csm, region=region,
            contract_start=contract_start.isoformat(), renewal_date=renewal.isoformat(),
            nps_score=nps, phase=phase, is_trial=int(is_trial),
            latent_health=round(latent, 2),
        )
        customers.append(row_c)
        subs.append(dict(
            customer_id=cid, plan=plan, mrr=spec["mrr"], annual_contract=int(not is_trial),
            seats=seats, monthly_credits=spec["credits"], api_quota=spec["api_quota"],
            billing_cycle="monthly" if plan in ("Trial", "Growth") else "annual",
            status="trial" if is_trial else "active",
            paywall_policy="soft_wall" if plan in ("Trial", "Growth") else "upgrade_prompt",
        ))

        # 12 周使用轨迹：高风险客户后期衰减，形成「连续 2 周下降」可识别信号
        base = latent / 100.0
        decay_start = rng.choice([6, 7, 8, 9]) if bucket == "low" else 99
        for w in range(1, WEEKS + 1):
            wk = f"W{w:02d}"
            week_date = EVAL_DATE - timedelta(days=(WEEKS - w) * 7)
            mult = 1.0
            if w >= decay_start:
                mult = max(0.18, 1.0 - 0.16 * (w - decay_start + 1))
            if bucket == "mid" and w >= 10:
                mult *= 0.88
            noise = rng.uniform(0.92, 1.08)
            act_ratio = clamp(base * mult * noise, 0.02, 1.0)
            active_seats = max(1, min(seats, round(seats * act_ratio)))
            sessions = max(1, round(seats * 3 * act_ratio * rng.uniform(0.8, 1.2)))
            modules_used = max(0, min(4, round(4 * clamp(base * mult * 1.1, 0, 1))))
            total_calls = max(1, round(sessions * rng.uniform(3, 6)))
            core_ratio = clamp(0.25 + 0.55 * base * mult, 0.05, 0.92)
            core_calls = max(0, round(total_calls * core_ratio))
            started = max(1, round(active_seats * rng.uniform(0.8, 1.6)))
            done_rate = clamp(0.35 + 0.62 * base * mult + rng.uniform(-0.07, 0.07), 0.05, 0.99)
            done = max(0, min(started, round(started * done_rate)))
            # 每周点数消耗 ≈ 活跃席位 × 12.5 点（对应约 50 次/席/月 AI 生成）
            credits_used = max(1, round(active_seats * 12.5 * rng.uniform(0.80, 1.20)))
            api_calls = round(core_calls * 0.25) if plan in ("Scale", "Enterprise") else 0
            weekly.append(dict(
                week_id=wk, customer_id=cid, active_seats=active_seats, sessions=sessions,
                core_calls=core_calls, total_calls=total_calls,
                key_tasks_started=started, key_tasks_done=done,
                credits_used=credits_used, api_calls=api_calls,
                _modules_used=modules_used,
            ))

        # 核心模块周调用
        used_mods = max(0, min(4, weekly[-1]["_modules_used"]))
        for m_idx, mod in enumerate(MODULES):
            calls = round(weekly[-1]["core_calls"] * (0.45 / max(1, used_mods))) if m_idx < used_mods else 0
            features.append(dict(customer_id=cid, module=mod, weekly_calls=calls))

        # 工单：低健康度客户更容易出现负面情绪
        neg_prob = {"high": 0.05, "mid": 0.22, "low": 0.52}[bucket]
        n_tickets = 2 if bucket == "low" else 1
        for t in range(n_tickets):
            neg = rng.random() < neg_prob
            sent = rng.choice([1, 2]) if neg else rng.choice([4, 5])
            prio = "P0" if (sent == 1 and rng.random() < 0.35) else rng.choice(["P1", "P2", "P3"])
            status = "OPEN" if (prio == "P0" and rng.random() < 0.6) else "CLOSED"
            created = EVAL_DATE - timedelta(days=rng.randint(2, 45))
            cat = rng.choice(["效果不达预期", "响应时效", "权限配置", "账单疑问", "功能咨询"])
            tickets.append(dict(
                ticket_id=f"T{cid[1:]}-{t+1:02d}", customer_id=cid,
                created_date=created.isoformat(), priority=prio,
                sentiment_score=sent, category=cat, status=status,
                resolved_hours=round(rng.uniform(1, 48), 1) if status == "CLOSED" else None,
                text_draft="工单情绪与问题类别为模拟生成，不含真实客户对话。",
            ))

        # 点数流水（近 4 周汇总入账 + 消耗，另外含加购包）
        credit_pack = rng.choice([0, 0, 0, 500, 1000]) if bucket == "high" else 0
        balance = spec["credits"]
        ledger.append(dict(
            entry_id=f"L{cid[1:]}-00", customer_id=cid,
            ts=(EVAL_DATE - timedelta(days=28)).isoformat(),
            delta=spec["credits"], reason="月度额度发放", balance_after=balance,
        ))
        if credit_pack:
            balance += credit_pack
            ledger.append(dict(
                entry_id=f"L{cid[1:]}-01", customer_id=cid,
                ts=(EVAL_DATE - timedelta(days=12)).isoformat(),
                delta=credit_pack, reason="点数包加购", balance_after=balance,
            ))
        for w in range(9, 13):
            used = weekly[w - 1]["credits_used"] * 4
            balance = max(0, balance - used)
            ledger.append(dict(
                entry_id=f"L{cid[1:]}-W{w:02d}", customer_id=cid,
                ts=(EVAL_DATE - timedelta(days=(12 - w) * 7)).isoformat(),
                delta=-used, reason="AI 生成消耗", balance_after=balance,
            ))
        invoices.append(dict(
            invoice_id=f"INV-{cid[1:]}", customer_id=cid, period="2026-12",
            amount=spec["mrr"], addon_credits=credit_pack,
            status="PAID" if not is_trial else "TRIAL",
        ))

        # 反事实结果：baseline（无 AI 分层） vs optimized（AI 4维 + CSM 人机协同）
        days_to_renewal = (renewal - EVAL_DATE).days
        p0_open = any(t["customer_id"] == cid and t["priority"] == "P0" and t["status"] == "OPEN" for t in tickets)
        neg_cnt = sum(1 for t in tickets if t["customer_id"] == cid and t["sentiment_score"] <= 2)
        w12 = weekly[-1]
        d1, d2, d3, d4, total, tier, ev = score_week(
            dict(w12, seats_purchased=seats, modules_used=w12["_modules_used"]),
            days_to_renewal, neg_cnt, p0_open,
        )
        latent_risk = clamp((100 - latent) / 100.0, 0.02, 0.95)

        legacy_alerted = int(days_to_renewal <= 30 or p0_open)
        ai_alerted = int(total < 60 or (days_to_renewal <= 60 and total < 70) or neg_cnt >= 2 or
                         (ev["active_seat_ratio"] < 0.30) or (d2 < 35 and d3 < 65))

        # 结果在 build_analytics.py 中基于最终规则命中结果 + 公共随机数(u_renew/u_exp)生成，
        # 保证「预警命中」与「流失标签」同源，避免规则重写导致评测口径漂移。
        outcomes.append(dict(
            customer_id=cid, scenario="counterfactual_sim",
            legacy_alerted=legacy_alerted, ai_alerted=ai_alerted,
            baseline_renewed=0, optimized_renewed=0,
            baseline_expanded=0, optimized_expanded=0,
            expansion_mrr=0.0,
            churn_label_baseline=0, churn_label_optimized=0,
            nps=nps, u_renew=rng.random(), u_exp=rng.random(), u_rescue=rng.random(),
        ))

    # 写库
    def insert_many(table, rows):
        clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
        cols = list(clean[0].keys())
        sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})"
        con.executemany(sql, [[r[c] for c in cols] for r in clean])

    for t, rows in [
        ("customers", customers), ("subscriptions", subs), ("weekly_usage", weekly),
        ("feature_usage", features), ("tickets", tickets), ("credit_ledger", ledger),
        ("billing_invoices", invoices), ("outcomes", outcomes),
    ]:
        insert_many(t, rows)
    con.commit()

    # 导出 CSV 镜像
    for t in ["customers", "subscriptions", "weekly_usage", "feature_usage",
              "tickets", "credit_ledger", "billing_invoices", "outcomes"]:
        cur = con.execute(f"SELECT * FROM {t}")
        cols = [d[0] for d in cur.description]
        with open(CSV_DIR / f"{t}.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(cur.fetchall())

    summary = {
        "seed": SEED, "eval_date": EVAL_DATE.isoformat(), "weeks": WEEKS,
        "customers": len(customers), "trial": sum(c["is_trial"] for c in customers),
        "weekly_rows": len(weekly), "tickets": len(tickets), "ledger_rows": len(ledger),
        "db_path": str(DB_PATH),
    }
    con.close()
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    build()
