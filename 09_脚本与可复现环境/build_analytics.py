# -*- coding: utf-8 -*-
"""项目6：健康度评分、规则引擎、评测集与指标看板数据生成。

运行：python -X utf8 09_脚本与可复现环境/build_analytics.py
依赖：build_data.py 已生成 03_数据与模拟资产/cs_ai_sim.db
"""
from __future__ import annotations

import csv
import json
import math
import sqlite3
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(r"D:\SaaS个人项目\06_客户成功AI助手与订阅商业化")
DATA = ROOT / "03_数据与模拟资产"
DB_PATH = DATA / "cs_ai_sim.db"
CSV_DIR = DATA / "csv"
DEMO_DIR = ROOT / "04_原型与Demo"
DASH_DIR = ROOT / "06_指标看板与复盘"
EVAL_DIR = ROOT / "05_评测集与badcase"
EVAL_DATE = date(2026, 12, 21)

WEIGHTS = {"d1": 0.30, "d2": 0.30, "d3": 0.25, "d4": 0.15}
UNIT_COST_BASE = 0.42    # 基线单次生成完全成本（元/次，模拟）
UNIT_COST_OPT = 0.28     # 优化后单次生成完全成本（元/次，模拟）
FIXED_INFRA_MONTH = 55000.0  # 固定基础设施月分摊（元/月，模拟）


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def tier_of(score):
    return "健康" if score >= 80 else "关注" if score >= 65 else "风险" if score >= 50 else "危急"


def SQL(con, q, *args):
    return con.execute(q, args).fetchall()


def main():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript("""
    DELETE FROM health_scores; DELETE FROM alerts; DELETE FROM leads;
    DELETE FROM qbr_drafts; DELETE FROM touchpoints;
    """)

    customers = {r["customer_id"]: dict(r) for r in SQL(con, "SELECT * FROM customers")}
    subs = {r["customer_id"]: dict(r) for r in SQL(con, "SELECT * FROM subscriptions")}
    outcomes = {r["customer_id"]: dict(r) for r in SQL(con, "SELECT * FROM outcomes")}
    weekly = defaultdict(dict)
    for r in SQL(con, "SELECT * FROM weekly_usage"):
        weekly[r["customer_id"]][r["week_id"]] = dict(r)
    feats = defaultdict(dict)
    for r in SQL(con, "SELECT * FROM feature_usage"):
        feats[r["customer_id"]][r["module"]] = r["weekly_calls"]
    tickets = defaultdict(list)
    for r in SQL(con, "SELECT * FROM tickets"):
        tickets[r["customer_id"]].append(dict(r))
    ledger = defaultdict(list)
    for r in SQL(con, "SELECT * FROM credit_ledger"):
        ledger[r["customer_id"]].append(dict(r))
    invoices = {r["customer_id"]: dict(r) for r in SQL(con, "SELECT * FROM billing_invoices")}

    scores = defaultdict(dict)
    # ---------- 1. 4维健康度评分（12周逐周，可解释证据） ----------
    for cid, c in customers.items():
        seats = max(1, c["seats_purchased"])
        renewal = date.fromisoformat(c["renewal_date"])
        for w in range(1, 13):
            wk = f"W{w:02d}"
            asof = EVAL_DATE - timedelta(days=(12 - w) * 7)
            u = weekly[cid][wk]
            modules_used = sum(1 for v in feats[cid].values() if v > 0)
            active_ratio = min(1.0, u["active_seats"] / seats)
            freq = min(1.0, u["sessions"] / max(10, seats * 3))
            d1 = round(clamp(100 * (0.6 * active_ratio + 0.4 * freq)), 1)

            core_ratio = u["core_calls"] / max(1, u["total_calls"])
            d2 = round(clamp(100 * (0.5 * (modules_used / 3.0) + 0.5 * (core_ratio / 0.75))), 1)

            done_rate = u["key_tasks_done"] / max(1, u["key_tasks_started"])
            vol = min(1.0, u["key_tasks_done"] / max(2, seats * 0.4))
            d3 = round(clamp(100 * (0.8 * done_rate + 0.2 * vol)), 1)

            neg_cnt = sum(1 for t in tickets[cid]
                          if date.fromisoformat(t["created_date"]) <= asof
                          and date.fromisoformat(t["created_date"]) >= asof - timedelta(days=30)
                          and t["sentiment_score"] <= 2)
            p0_open = any(t["priority"] == "P0" and t["status"] == "OPEN"
                          and date.fromisoformat(t["created_date"]) <= asof for t in tickets[cid])
            days_left = (renewal - asof).days
            d4 = 100 - 22 * neg_cnt - (18 if p0_open else 0)
            d4 -= 10 if days_left <= 30 else 6 if days_left <= 60 else 3 if days_left <= 90 else 0
            d4 = round(clamp(d4), 1)

            total = round(WEIGHTS["d1"] * d1 + WEIGHTS["d2"] * d2 + WEIGHTS["d3"] * d3 + WEIGHTS["d4"] * d4, 1)
            ev = {
                "active_ratio": round(active_ratio, 3), "sessions": u["sessions"],
                "core_call_ratio": round(core_ratio, 3), "modules_used": modules_used,
                "task_done_rate": round(done_rate, 3), "neg_ticket_cnt_30d": neg_cnt,
                "p0_open": int(p0_open), "days_to_renewal": days_left,
            }
            scores[cid][wk] = dict(
                d1_activity=d1, d2_adoption=d2, d3_task=d3, d4_sentiment_renewal=d4,
                total_score=total, tier=tier_of(total), evidence_json=json.dumps(ev, ensure_ascii=False),
                evidence=ev,
            )
        # 2周趋势
        for wk in scores[cid]:
            idx = int(wk[1:])
            prev = scores[cid].get(f"W{idx-2:02d}")
            scores[cid][wk]["trend_2w"] = round(scores[cid][wk]["total_score"] - prev["total_score"], 1) if prev else 0.0

    # 落 health_scores
    con.executemany("""INSERT INTO health_scores
        (customer_id, week_id, d1_activity, d2_adoption, d3_task, d4_sentiment_renewal,
         total_score, tier, trend_2w, evidence_json) VALUES (?,?,?,?,?,?,?,?,?,?)""",
        [(cid, wk, s["d1_activity"], s["d2_adoption"], s["d3_task"], s["d4_sentiment_renewal"],
          s["total_score"], s["tier"], s["trend_2w"], s["evidence_json"])
         for cid in customers for wk, s in scores[cid].items()])

    # ---------- 2. 流失预警规则引擎（可解释，带 rule_id 与证据） ----------
    alerts, alert_level, alert_rules = [], {}, defaultdict(list)
    for cid, c in customers.items():
        s = scores[cid]["W12"]
        ev = s["evidence"]
        rules = []
        if s["total_score"] < 65 and s["trend_2w"] <= -3:
            rules.append(("R-C01", "高危",
                f"健康度{s['total_score']}<65 且近2周下降{abs(s['trend_2w'])}分(≥3分)",
                f"活跃占比{ev['active_ratio']:.0%} / 任务完成率{ev['task_done_rate']:.0%}"))
        if ev["days_to_renewal"] <= 60 and s["total_score"] < 72:
            rules.append(("R-C02", "高危",
                f"距到期{ev['days_to_renewal']}天(≤60) 且健康度{s['total_score']}<72",
                f"续费日{c['renewal_date']} / D4={s['d4_sentiment_renewal']}"))
        if ev["neg_ticket_cnt_30d"] >= 2 or ev["p0_open"]:
            rules.append(("R-C03", "中危",
                f"近30天负面工单{ev['neg_ticket_cnt_30d']}条 或 P0未关闭={bool(ev['p0_open'])}",
                f"D4情绪与到期分={s['d4_sentiment_renewal']}"))
        if ev["active_ratio"] < 0.35 and scores[cid]["W11"]["evidence"]["active_ratio"] < 0.35:
            rules.append(("R-C04", "中危",
                f"活跃席位占比{ev['active_ratio']:.0%}<35% 连续2周",
                f"W11={scores[cid]['W11']['evidence']['active_ratio']:.0%} / W12={ev['active_ratio']:.0%}"))
        if s["d2_adoption"] < 48 and s["d3_task"] < 72:
            rules.append(("R-C05", "中危",
                f"核心功能渗透{s['d2_adoption']}<48 且关键任务完成{s['d3_task']}<72",
                f"覆盖模块{ev['modules_used']}个 / 核心调用占比{ev['core_call_ratio']:.0%}"))
        level = "高危" if any(r[1] == "高危" for r in rules) else "中危" if rules else "无"
        alert_level[cid] = level
        for rid, lv, reason, proof in rules:
            alerts.append(dict(
                alert_id=f"A-{cid}-{rid}", customer_id=cid, rule_id=rid, level=lv,
                evidence=f"{reason}；证据：{proof}", created_week="W12", status="OPEN" if level != "无" else "NONE",
            ))
            alert_rules[cid].append(rid)

    con.executemany("""INSERT INTO alerts (alert_id, customer_id, rule_id, level, evidence, created_week, status)
        VALUES (?,?,?,?,?,?,?)""",
        [(a["alert_id"], a["customer_id"], a["rule_id"], a["level"], a["evidence"], a["created_week"], a["status"])
         for a in alerts])

    # 回写 outcomes.ai_alerted，并基于最终规则命中 + 公共随机数生成反事实结果
    for cid, c in customers.items():
        o = outcomes[cid]
        ai_al = int(alert_level[cid] != "无")
        s = scores[cid]["W12"]
        ev = s["evidence"]
        # 未干预续费概率由当期可观测健康度与到期/工单风险决定（模拟假设，保证行为与标签同源）
        p_base = clamp(0.02 + 0.0105 * s["total_score"]
                       - (0.05 if ev["days_to_renewal"] <= 60 else 0)
                       - 0.04 * min(ev["neg_ticket_cnt_30d"], 2), 0.05, 0.98)
        # 同一流失真值(b_renew)下评估两代规则召回率；优化情景仅对「命中预警」的客户模拟挽回
        b_renew = int(o["u_renew"] < p_base) if not c["is_trial"] else 0
        rescued = int(ai_al and o["u_rescue"] < 0.30)
        o_renew = int(b_renew or rescued) if not c["is_trial"] else 0

        last4 = sum(weekly[cid][f"W{w:02d}"]["credits_used"] for w in range(9, 13)) * 4
        credit_rate = min(1.0, last4 / max(1, subs[cid]["monthly_credits"]))
        eligible = (not c["is_trial"]) and s["total_score"] >= 72 and (credit_rate >= 0.65 or s["evidence"]["active_ratio"] >= 0.85)
        p_exp_b = 0.12 if eligible else 0.015
        p_exp_o = (0.42 if eligible else 0.04) if s["total_score"] >= 72 else p_exp_b
        b_exp = int(o["u_exp"] < p_exp_b)
        o_exp = int(o["u_exp"] < p_exp_o)
        exp_mrr = round(subs[cid]["mrr"] * 0.25, 2) if o_exp else 0.0

        con.execute("""UPDATE outcomes SET ai_alerted=?, baseline_renewed=?, optimized_renewed=?,
            baseline_expanded=?, optimized_expanded=?, expansion_mrr=?,
            churn_label_baseline=?, churn_label_optimized=? WHERE customer_id=?""",
            (ai_al, b_renew, o_renew, b_exp, o_exp, exp_mrr,
             int(1 - b_renew) if not c["is_trial"] else 0,
             int(1 - o_renew) if not c["is_trial"] else 0, cid))
        o.update(ai_alerted=ai_al, baseline_renewed=b_renew, optimized_renewed=o_renew,
                 baseline_expanded=b_exp, optimized_expanded=o_exp, expansion_mrr=exp_mrr,
                 churn_label_baseline=int(1 - b_renew) if not c["is_trial"] else 0,
                 churn_label_optimized=int(1 - o_renew) if not c["is_trial"] else 0)

    outcomes = {r["customer_id"]: dict(r) for r in SQL(con, "SELECT * FROM outcomes")}

    # ---------- 3. 增购线索规则 ----------
    leads = []
    for cid, c in customers.items():
        if c["is_trial"]:
            continue
        s = scores[cid]["W12"]
        ev = s["evidence"]
        plan = c["plan"]
        spec_mrr = subs[cid]["mrr"]
        credit_cap = subs[cid]["monthly_credits"]
        last4 = sum(weekly[cid][f"W{w:02d}"]["credits_used"] for w in range(9, 13)) * 4
        credit_rate = min(1.0, last4 / max(1, credit_cap))
        open_p01 = any(t["priority"] in ("P0", "P1") and t["status"] == "OPEN" for t in tickets[cid])
        api_4w = sum(weekly[cid][f"W{w:02d}"]["api_calls"] for w in range(9, 13))
        found = []
        if credit_rate >= 0.85 and not open_p01:
            found.append(("R-U01", "点数包增购", 180.0, 0.88,
                          f"近4周点数使用率{credit_rate:.0%}≥85% 且无未关闭P0/P1工单"))
        if ev["active_ratio"] >= 0.90 and weekly[cid]["W12"]["active_seats"] > weekly[cid]["W08"]["active_seats"] * 1.2:
            uplift = round(subs[cid]["seats"] * 0.2 * 60, 1)
            found.append(("R-U02", "席位增购", uplift, 0.82,
                          f"席位活跃率{ev['active_ratio']:.0%}≥90% 且近4周活跃席位增长>20%"))
        if s["total_score"] >= 80 and s["d3_task"] >= 85 and ev["modules_used"] < 4:
            found.append(("R-U03", "模块增购", 600.0, 0.76,
                          f"健康度{s['total_score']}≥80、任务完成{s['d3_task']}≥85、仅用{ev['modules_used']}/4模块"))
        if ev["days_to_renewal"] <= 90 and (c["nps_score"] or 0) >= 9 and api_4w > 0 and plan in ("Growth", "Scale"):
            found.append(("R-U04", "白标/API升级", max(800.0, round(12000 - spec_mrr, 0) * 0.5), 0.71,
                          f"到期≤90天、NPS={c['nps_score']}≥9、近4周API调用{api_4w}次"))
        for idx, (rid, ltype, uplift, conf, proof) in enumerate(found, start=1):
            leads.append(dict(
                lead_id=f"L-{cid}-{rid}", customer_id=cid, rule_id=rid,
                lead_type=ltype, est_mrr_uplift=uplift, confidence=conf,
                evidence=proof, status="PENDING_CSM_REVIEW",
            ))

    con.executemany("""INSERT INTO leads (lead_id, customer_id, rule_id, lead_type, est_mrr_uplift,
        confidence, evidence, status) VALUES (?,?,?,?,?,?,?,?)""",
        [(l["lead_id"], l["customer_id"], l["rule_id"], l["lead_type"], l["est_mrr_uplift"],
          l["confidence"], l["evidence"], l["status"]) for l in leads])

    # ---------- 4. QBR 价值报告草稿（模板化规则生成，标注需人工复核） ----------
    qbr_rows = []
    ranked = sorted([cid for cid in customers if not customers[cid]["is_trial"]],
                    key=lambda x: -(subs[x]["mrr"] + outcomes[x]["expansion_mrr"]))[:12]
    for cid in ranked:
        c, s, ev, o = customers[cid], scores[cid]["W12"], scores[cid]["W12"]["evidence"], outcomes[cid]
        total_mrr = subs[cid]["mrr"] + (o["expansion_mrr"] if o["optimized_expanded"] else 0)
        value = (f"近12周累计完成关键任务 {sum(weekly[cid][f'W{w:02d}']['key_tasks_done'] for w in range(9,13))} 次，"
                 f"任务完成率 {ev['task_done_rate']:.0%}；覆盖 {ev['modules_used']}/4 个核心模块，"
                 f"核心功能调用占比 {ev['core_call_ratio']:.0%}；周活跃席位 {ev['active_ratio']:.0%}。")
        risks = "；".join(alert_rules[cid]) if alert_rules[cid] else "未命中流失预警规则，需关注到期与席位变化。"
        nxt = ("安排 CSM 复核证据并确认续费方案" if alert_level[cid] != "无"
               else "基于点数/席位使用率评估增购提案")
        draft = dict(
            draft_id=f"QBR-{cid}-2026Q4", customer_id=cid, period="2026Q4",
            headline=f"{c['name']}｜{c['plan']}｜健康度{s['total_score']}（{s['tier']}）｜当前MRR ¥{total_mrr:,.0f}",
            value_points=value,
            risk_points=f"预警规则：{risks}；距到期{ev['days_to_renewal']}天；NPS={c['nps_score']}。",
            next_steps=f"{nxt}。（模拟AI草稿，必须经CSM人工复核后方可对客发送）",
            human_review_status="DRAFT_PENDING_HUMAN",
        )
        con.execute("""INSERT INTO qbr_drafts VALUES (?,?,?,?,?,?,?,?)""",
                    (draft["draft_id"], cid, draft["period"], draft["headline"],
                     draft["value_points"], draft["risk_points"], draft["next_steps"],
                     draft["human_review_status"]))
        qbr_rows.append(draft)

    # ---------- 5. CSM 人机协同触达与人工决策日志 ----------
    tps = []
    for cid in customers:
        if alert_level[cid] == "无":
            continue
        s = scores[cid]["W12"]
        rule_str = ",".join(alert_rules[cid])
        ai_draft = (f"【AI建议·{alert_level[cid]}】命中 {rule_str}。健康度 {s['total_score']}（{s['tier']}），"
                    f"建议 CSM 在 48h 内复核活跃度与工单证据，确认后发送关怀/续费前置沟通草稿。")
        # 人工决策（模拟）：高危采纳率高，部分驳回原因是「已线下沟通/季节性波动」
        key = sum(ord(ch) for ch in cid)
        if key % 7 == 0:
            decision, reason, send = "驳回", "CSM判断为季节性波动，已有线下沟通记录，暂不触达", "NOT_SENT"
        elif key % 5 == 0:
            decision, reason, send = "延期", "等待本周账单核对完成后再决定触达时机", "SCHEDULED"
        else:
            decision, reason, send = "采纳", "证据链完整，命中高危/中危规则，同意生成对客草稿", "SIMULATED_SENT"
        tps.append(dict(
            touchpoint_id=f"TP-{cid}", customer_id=cid, rule_id=rule_str,
            trigger_type="CHURN_ALERT", ai_draft=ai_draft, csm_decision=decision,
            csm_reason=reason, channel="企微/邮件（模拟）", send_status=send,
            decided_at="2026-12-21T16:00:00+08:00",
        ))
    con.executemany("""INSERT INTO touchpoints VALUES (?,?,?,?,?,?,?,?,?,?)""",
        [(t["touchpoint_id"], t["customer_id"], t["rule_id"], t["trigger_type"], t["ai_draft"],
          t["csm_decision"], t["csm_reason"], t["channel"], t["send_status"], t["decided_at"])
         for t in tps])

    # ---------- 6. 指标口径与优化前后对比（同客户群模拟对照，非线上 A/B） ----------
    paid = [cid for cid in customers if not customers[cid]["is_trial"]]
    trial = [cid for cid in customers if customers[cid]["is_trial"]]
    cohort60 = [cid for cid in paid if 0 <= (date.fromisoformat(customers[cid]["renewal_date"]) - EVAL_DATE).days <= 60]
    generations_4w = sum(weekly[cid][f"W{w:02d}"]["credits_used"] for cid in customers for w in range(9, 13))
    gen_month = round(generations_4w)  # 4周近似为1个月

    # 试用转付费：按试用潜质分排序，基线模拟 Top4 自主转化，优化后软付费墙+价值引导 Top6 转化
    trial_sorted = sorted(trial, key=lambda x: -customers[x]["latent_health"])
    trial_conv_base = trial_sorted[:4]
    trial_conv_opt = trial_sorted[:6]

    def agg(scenario):
        renewed = sum(outcomes[c]["baseline_renewed" if scenario == "baseline" else "optimized_renewed"] for c in paid)
        renewed60 = sum(outcomes[c]["baseline_renewed" if scenario == "baseline" else "optimized_renewed"] for c in cohort60)
        expanded = sum(outcomes[c]["baseline_expanded" if scenario == "baseline" else "optimized_expanded"] for c in paid)
        exp_mrr = sum(outcomes[c]["expansion_mrr"] for c in paid
                      if (outcomes[c]["baseline_expanded"] if scenario == "baseline" else outcomes[c]["optimized_expanded"]))
        mrr = sum(subs[c]["mrr"] for c in paid) + exp_mrr
        tc = len(trial_conv_base if scenario == "baseline" else trial_conv_opt)
        unit = UNIT_COST_BASE if scenario == "baseline" else UNIT_COST_OPT
        gen_cost = gen_month * unit
        gross = (mrr - gen_cost - FIXED_INFRA_MONTH) / mrr
        trial_conv_rate = tc / len(trial)
        alerts_triggered = sum(outcomes[c]["legacy_alerted" if scenario == "baseline" else "ai_alerted"] for c in paid)
        # 同一流失真值（未干预情景流失）下评估新旧规则的预警召回率
        churners = [c for c in paid if outcomes[c]["churn_label_baseline"] == 1]
        hit = sum(outcomes[c]["legacy_alerted" if scenario == "baseline" else "ai_alerted"] for c in churners)
        recall = hit / len(churners) if churners else 0.0
        nps_scores = [(customers[c]["nps_score"] or 0) + (2 if scenario == "optimized" and outcomes[c]["ai_alerted"] else 0) for c in paid]
        nps = 100 * (sum(1 for v in nps_scores if v >= 9) - sum(1 for v in nps_scores if v <= 6)) / len(nps_scores)
        return dict(
            scenario=scenario, paid_customers=len(paid), cohort60=len(cohort60),
            renewal_rate_60d=renewed60 / len(cohort60),
            renewal_rate_all=renewed / len(paid),
            churn_count=len(churners), alert_triggered=alerts_triggered,
            alert_recall=recall,
            trial_converted=tc, trial_total=len(trial), trial_to_paid=trial_conv_rate,
            mrr=mrr, arpu=mrr / len(paid), expansion_count=expanded, expansion_mrr=exp_mrr,
            generations_month=gen_month, unit_cost=unit, gen_cost_month=gen_cost,
            fixed_infra_month=FIXED_INFRA_MONTH, gross_margin=gross, nps=nps,
        )

    m_base, m_opt = agg("baseline"), agg("optimized")

    # 混淆矩阵（AI 预警 vs 固定流失真值 churn_label_baseline）
    tp = sum(1 for c in paid if outcomes[c]["ai_alerted"] and outcomes[c]["churn_label_baseline"])
    fp = sum(1 for c in paid if outcomes[c]["ai_alerted"] and not outcomes[c]["churn_label_baseline"])
    fn = sum(1 for c in paid if not outcomes[c]["ai_alerted"] and outcomes[c]["churn_label_baseline"])
    tn = sum(1 for c in paid if not outcomes[c]["ai_alerted"] and not outcomes[c]["churn_label_baseline"])
    prev = tp / (tp + fn)
    recall = tp / (tp + fn)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    cm = dict(TP=tp, FP=fp, FN=fn, TN=tn,
              prevalence=round((tp + fn) / (tp + fp + fn + tn), 4),
              recall=round(recall, 4), precision=round(precision, 4), f1=round(f1, 4),
              specificity=round(tn / (tn + fp), 4) if (tn + fp) else 0.0)

    # A/B 样本量（两比例 Z 检验）
    def ab_n(p1, mde, alpha=0.05, power=0.80):
        z_a, z_b = 1.959964, 0.841621
        p2 = p1 + mde
        pbar = (p1 + p2) / 2
        num = (z_a * math.sqrt(2 * pbar * (1 - pbar)) + z_b * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
        return math.ceil(num / (mde ** 2))

    ab = {
        "exp1_trial_paywall": {
            "name": "软付费墙+价值提示 vs 硬付费墙",
            "primary_metric": "试用转付费率", "baseline": m_base["trial_to_paid"],
            "mde_abs": 0.04, "alpha": 0.05, "power": 0.80,
            "n_per_arm": ab_n(m_base["trial_to_paid"], 0.04),
            "guardrails": ["NPS下降≤3", "试用投诉率≤2%", "付费墙跳过率"],
        },
        "exp2_alert_sop": {
            "name": "AI分层+CSM人机协同 vs 纯CSM经验触达",
            "primary_metric": "60天续费率", "baseline": m_base["renewal_rate_60d"],
            "mde_abs": 0.06, "alpha": 0.05, "power": 0.80,
            "n_per_arm": ab_n(m_base["renewal_rate_60d"], 0.06),
            "guardrails": ["CSM人均工时增幅≤15%", "客户投诉率不升", "误报触达率≤25%"],
        },
        "note": "样本量按两比例双侧Z检验计算；本项目120家模拟客户仅用于口径演示，统计功效不足，不可作为线上结论。",
    }

    con.commit()

    # ---------- 7. 导出派生表 CSV ----------
    derived = {
        "health_scores": ["customer_id","week_id","d1_activity","d2_adoption","d3_task",
                          "d4_sentiment_renewal","total_score","tier","trend_2w","evidence_json"],
        "alerts": ["alert_id","customer_id","rule_id","level","evidence","created_week","status"],
        "leads": ["lead_id","customer_id","rule_id","lead_type","est_mrr_uplift","confidence","evidence","status"],
        "qbr_drafts": ["draft_id","customer_id","period","headline","value_points","risk_points","next_steps","human_review_status"],
        "touchpoints": ["touchpoint_id","customer_id","rule_id","trigger_type","ai_draft","csm_decision","csm_reason","channel","send_status","decided_at"],
    }
    for table, cols in derived.items():
        with open(CSV_DIR / f"{table}.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(con.execute(f"SELECT {','.join(cols)} FROM {table}").fetchall())

    # ---------- 8. 生成 Demo / 看板 JSON ----------
    cust_view = []
    for cid, c in customers.items():
        s = scores[cid]["W12"]
        o = outcomes[cid]
        cust_view.append(dict(
            customer_id=cid, name=c["name"], industry=c["industry"], plan=c["plan"],
            csm_owner=c["csm_owner"], renewal_date=c["renewal_date"],
            days_to_renewal=s["evidence"]["days_to_renewal"],
            nps=c["nps_score"], mrr=subs[cid]["mrr"], seats=c["seats_purchased"],
            d1=s["d1_activity"], d2=s["d2_adoption"], d3=s["d3_task"], d4=s["d4_sentiment_renewal"],
            score=s["total_score"], tier=s["tier"], trend_2w=s["trend_2w"],
            evidence=s["evidence"], alert_level=alert_level[cid],
            alert_rules=alert_rules[cid],
            churn_label=o["churn_label_baseline"],
            expanded=o["optimized_expanded"],
            trend=[scores[cid][f"W{w:02d}"]["total_score"] for w in range(1, 13)],
        ))
    demo_payload = dict(
        meta=dict(seed=20261222, eval_date=EVAL_DATE.isoformat(), customers=len(cust_view),
                  note="全量模拟/自测数据，AI输出为规则引擎+模板生成，未接入真实客户与真实LLM"),
        weights=WEIGHTS,
        customers=cust_view,
        alerts=alerts,
        leads=leads,
        qbr_drafts=qbr_rows,
        touchpoints=tps,
        metrics=dict(baseline=m_base, optimized=m_opt, confusion_matrix=cm, ab=ab),
        pricing=[
            dict(plan="Trial", name="试用版", price=0, seats=3, credits=50, api="不支持",
                 paywall="软墙：点数耗尽后只读历史+升级引导", target="14天验证"),
            dict(plan="Growth", name="专业版", price=1200, seats=15, credits=1000, api="不支持",
                 paywall="点数包 ¥180/500点；超额软墙", target="中小企业"),
            dict(plan="Scale", name="团队版", price=3800, seats=50, credits=4000, api="20,000次/月",
                 paywall="增购席位 ¥60/席/月；API超额 ¥0.08/次", target="成长型客户"),
            dict(plan="Enterprise", name="企业白标版", price=12000, seats=120, credits=20000, api="200,000次/月",
                 paywall="定制额度+专属CSM+SLA 1h", target="大客户/渠道商"),
        ],
        cost_model=dict(
            unit_cost_baseline=UNIT_COST_BASE, unit_cost_optimized=UNIT_COST_OPT,
            fixed_infra_month=FIXED_INFRA_MONTH,
            breakdown=[
                dict(item="模型推理-输入", baseline=0.11, optimized=0.07, note="1.2k tokens；优化后按复杂度路由轻量模型"),
                dict(item="模型推理-输出", baseline=0.16, optimized=0.10, note="0.6k tokens；优化后QBR模板缓存复用"),
                dict(item="检索与向量基础设施", baseline=0.10, optimized=0.07, note="嵌入、召回与重排，缓存命中率35%"),
                dict(item="存储/带宽/监控分摊", baseline=0.05, optimized=0.04, note="按生成次数均摊"),
            ],
            credit_price=0.90, generation_cost_margin=round(1 - UNIT_COST_OPT / 0.90, 4),
        ),
    )
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    DASH_DIR.mkdir(parents=True, exist_ok=True)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    (DEMO_DIR / "demo_data.json").write_text(json.dumps(demo_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (DASH_DIR / "dashboard_data.json").write_text(json.dumps(
        dict(metrics=demo_payload["metrics"], tier_dist=_tier_dist(cust_view),
             alert_rule_dist=_rule_dist(alerts), lead_type_dist=_lead_dist(leads),
             cost_model=demo_payload["cost_model"], customers=cust_view),
        ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 9. 评测集 CSV（逐客户标注 + 规则命中 + 人工决策） ----------
    tps_by_cid = {t["customer_id"]: t for t in tps}
    leads_by_cid = defaultdict(list)
    for l in leads:
        leads_by_cid[l["customer_id"]].append(l["rule_id"])
    with open(EVAL_DIR / "评测集.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["customer_id","plan","health_score","tier","trend_2w","days_to_renewal",
                    "legacy_alerted","ai_alerted","churn_ground_truth","renewed_after_intervention",
                    "ai_rules","lead_rules","optimized_expanded","csm_decision","eval_split"])
        for row in cust_view:
            cid = row["customer_id"]
            o = outcomes[cid]
            w.writerow([cid, row["plan"], row["score"], row["tier"], row["trend_2w"], row["days_to_renewal"],
                        o["legacy_alerted"], o["ai_alerted"], o["churn_label_baseline"],
                        o["optimized_renewed"], "|".join(row["alert_rules"]),
                        "|".join(leads_by_cid[cid]), o["optimized_expanded"],
                        tps_by_cid[cid]["csm_decision"] if cid in tps_by_cid else "无预警",
                        "train_dev" if int(cid[1:]) % 5 != 0 else "holdout"])

    # badcase 表：漏报FN + 误报FP + 人工驳回 + 增购误触发边界
    bad_rows = []
    for c in cust_view:
        cid = c["customer_id"]
        if c["churn_label"] and c["alert_level"] == "无":
            bad_rows.append([cid, "漏报(FN)", "AI未预警但实际流失",
                             f"健康度{c['score']}、趋势{c['trend_2w']}、到期{c['days_to_renewal']}天",
                             "流失由突发组织变动/预算冻结导致，行为指标滞后",
                             "增加「合同窗口+联系人变更/登录中断」外部信号；人工季度复盘补标"])
        elif not c["churn_label"] and c["alert_level"] == "高危":
            bad_rows.append([cid, "误报(FP)", "高危预警但实际续费",
                             f"规则{','.join(c['alert_rules'])}；健康度{c['score']}",
                             "季节性淡季或年度预算审批期被误判为衰减",
                             "加入去年同期同比基线；高危触达前强制CSM复核季节性标签"])
    for t in tps:
        if t["csm_decision"] == "驳回":
            bad_rows.append([t["customer_id"], "人工驳回", "AI建议被CSM否决",
                             t["rule_id"], t["csm_reason"],
                             "将「已有线下沟通/季节性波动」沉淀为抑制标签，写入决策日志再训练"])
    for l in leads:
        cid = l["customer_id"]
        if not outcomes[cid]["optimized_expanded"] and l["confidence"] >= 0.85:
            bad_rows.append([cid, "增购未转化", "高置信线索未成交",
                             f"{l['rule_id']} {l['lead_type']} 预计+¥{l['est_mrr_uplift']}",
                             "预算周期未到或决策人未覆盖，评分未纳入采购角色信号",
                             "补充决策链完整度字段；线索有效期90天并自动降级"])
    with open(EVAL_DIR / "badcase表.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["customer_id","badcase_type","现象","触发证据/规则","根因假设","改进措施"])
        w.writerows(bad_rows[:40])

    (EVAL_DIR / "eval_summary.json").write_text(json.dumps(
        dict(confusion_matrix=cm, baseline=m_base, optimized=m_opt, ab=ab,
             badcase_count=len(bad_rows), validation="模拟/自测：固定种子20261222，SQL复算见verify.py"),
        ensure_ascii=False, indent=2), encoding="utf-8")

    con.close()
    print(json.dumps(dict(
        baseline={k: round(v, 4) if isinstance(v, float) else v for k, v in m_base.items()},
        optimized={k: round(v, 4) if isinstance(v, float) else v for k, v in m_opt.items()},
        confusion_matrix=cm, alerts=len(alerts), leads=len(leads),
        qbr_drafts=len(qbr_rows), touchpoints=len(tps), badcases=len(bad_rows),
    ), ensure_ascii=False, indent=2))


def _tier_dist(rows):
    return {t: sum(1 for r in rows if r["tier"] == t) for t in ["健康", "关注", "风险", "危急"]}


def _rule_dist(alerts):
    return {r: sum(1 for a in alerts if a["rule_id"] == r) for r in ["R-C01","R-C02","R-C03","R-C04","R-C05"]}


def _lead_dist(leads):
    return {r: sum(1 for l in leads if l["rule_id"] == r) for r in ["R-U01","R-U02","R-U03","R-U04"]}


if __name__ == "__main__":
    main()
