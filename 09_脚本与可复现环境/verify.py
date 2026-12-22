# -*- coding: utf-8 -*-
"""项目6验收脚本：SQL 复算全部模拟指标、校验人工决策与项目边界。

运行：python -X utf8 09_脚本与可复现环境/verify.py
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(r"D:\SaaS个人项目\06_客户成功AI助手与订阅商业化")
DB = ROOT / "03_数据与模拟资产" / "cs_ai_sim.db"
EVAL_DATE = "2026-12-21"
UNIT_BASE, UNIT_OPT, FIXED = 0.42, 0.28, 55000.0

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
q = lambda s, *a: con.execute(s, a).fetchall()
one = lambda s, *a: con.execute(s, a).fetchone()[0]

checks = []


def chk(name, actual, expected, tol=1e-6):
    ok = abs(actual - expected) <= tol if isinstance(actual, (int, float)) else actual == expected
    checks.append(dict(check=name, actual=actual, expected=expected, ok=ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: actual={actual} expected={expected}")


summary = json.loads((ROOT / "05_评测集与badcase" / "eval_summary.json").read_text(encoding="utf-8"))
base, opt, cm = summary["baseline"], summary["optimized"], summary["confusion_matrix"]

# 1. 数据规模
chk("客户总数", one("SELECT COUNT(*) FROM customers"), 120)
chk("试用客户数", one("SELECT COUNT(*) FROM customers WHERE is_trial=1"), 24)
chk("付费客户数", one("SELECT COUNT(*) FROM customers WHERE is_trial=0"), 96)
chk("周度用量行数", one("SELECT COUNT(*) FROM weekly_usage"), 1440)
chk("健康度评分行数", one("SELECT COUNT(*) FROM health_scores"), 1440)

# 2. 混淆矩阵与召回率
tp = one("SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE c.is_trial=0 AND o.ai_alerted=1 AND o.churn_label_baseline=1")
fp = one("SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE c.is_trial=0 AND o.ai_alerted=1 AND o.churn_label_baseline=0")
fn = one("SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE c.is_trial=0 AND o.ai_alerted=0 AND o.churn_label_baseline=1")
tn = one("SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE c.is_trial=0 AND o.ai_alerted=0 AND o.churn_label_baseline=0")
chk("混淆矩阵 TP", tp, cm["TP"]); chk("混淆矩阵 FP", fp, cm["FP"])
chk("混淆矩阵 FN", fn, cm["FN"]); chk("混淆矩阵 TN", tn, cm["TN"])
chk("AI预警召回率", round(tp / (tp + fn), 4), cm["recall"], 1e-4)
legacy_hit = one("SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE c.is_trial=0 AND o.legacy_alerted=1 AND o.churn_label_baseline=1")
chk("旧规则召回率", round(legacy_hit / (tp + fn), 4), base["alert_recall"], 1e-4)

# 3. 60天续费率
cohort = "c.is_trial=0 AND julianday(c.renewal_date)-julianday(?) BETWEEN 0 AND 60"
r60_b = one(f"SELECT SUM(o.baseline_renewed) FROM outcomes o JOIN customers c USING(customer_id) WHERE {cohort}", EVAL_DATE) / one(f"SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE {cohort}", EVAL_DATE)
r60_o = one(f"SELECT SUM(o.optimized_renewed) FROM outcomes o JOIN customers c USING(customer_id) WHERE {cohort}", EVAL_DATE) / one(f"SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE {cohort}", EVAL_DATE)
chk("基线60天续费率", round(r60_b, 4), round(base["renewal_rate_60d"], 4), 1e-4)
chk("优化60天续费率", round(r60_o, 4), round(opt["renewal_rate_60d"], 4), 1e-4)

# 4. MRR / ARPU / 毛利率
mrr_base = one("SELECT SUM(s.mrr)+SUM(o.baseline_expanded*o.expansion_mrr) FROM subscriptions s JOIN outcomes o USING(customer_id) JOIN customers c USING(customer_id) WHERE c.is_trial=0")
mrr_opt = one("SELECT SUM(s.mrr)+SUM(o.optimized_expanded*o.expansion_mrr) FROM subscriptions s JOIN outcomes o USING(customer_id) JOIN customers c USING(customer_id) WHERE c.is_trial=0")
chk("基线MRR", mrr_base, base["mrr"], 1e-2)
chk("优化MRR", mrr_opt, opt["mrr"], 1e-2)
chk("基线ARPU", round(mrr_base / 96, 2), round(base["arpu"], 2), 1e-2)
chk("优化ARPU", round(mrr_opt / 96, 2), round(opt["arpu"], 2), 1e-2)
gens = one("SELECT SUM(credits_used) FROM weekly_usage WHERE week_id IN ('W09','W10','W11','W12')")
chk("月生成量(点数口径)", gens, opt["generations_month"])
chk("基线毛利率", round((mrr_base - gens * UNIT_BASE - FIXED) / mrr_base, 4), round(base["gross_margin"], 4), 1e-4)
chk("优化毛利率", round((mrr_opt - gens * UNIT_OPT - FIXED) / mrr_opt, 4), round(opt["gross_margin"], 4), 1e-4)

# 5. 试用转付费（模拟 Top4/Top6）
trial_rank = [r["customer_id"] for r in q("SELECT customer_id FROM customers WHERE is_trial=1 ORDER BY latent_health DESC")]
chk("基线试用转付费率", round(4 / len(trial_rank), 4), round(base["trial_to_paid"], 4), 1e-4)
chk("优化试用转付费率", round(6 / len(trial_rank), 4), round(opt["trial_to_paid"], 4), 1e-4)

# 6. NPS
nps_b = 100 * (one("SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE c.is_trial=0 AND o.nps>=9")
               - one("SELECT COUNT(*) FROM outcomes o JOIN customers c USING(customer_id) WHERE c.is_trial=0 AND o.nps<=6")) / 96
chk("基线NPS", round(nps_b, 2), round(base["nps"], 2), 1e-2)

# 7. 人工决策与边界检查
chk("人工决策记录数", one("SELECT COUNT(*) FROM touchpoints"), sum(1 for t in json.loads((ROOT / "04_原型与Demo" / "demo_data.json").read_text(encoding="utf-8"))["touchpoints"]))
chk("无真实对外发送", one("SELECT COUNT(*) FROM touchpoints WHERE send_status='REAL_SENT'"), 0)
chk("QBR草稿待人工复核", one("SELECT COUNT(*) FROM qbr_drafts WHERE human_review_status='DRAFT_PENDING_HUMAN'"), 12)
chk("预警均带规则ID", one("SELECT COUNT(*) FROM alerts WHERE rule_id IS NULL OR rule_id=''"), 0)
chk("线索均带证据", one("SELECT COUNT(*) FROM leads WHERE evidence IS NULL OR evidence=''"), 0)

# 8. 项目边界：核心产物均在项目6目录内
required = [
    "00_前置准备与索引/前置准备报告.md", "00_前置准备与索引/人工待办清单.md", "00_前置准备与索引/README.md",
    "01_PRD与商业化方案/PRD_客户成功AI助手与订阅商业化.md",
    "01_PRD与商业化方案/商业化定价与成本模型.md", "01_PRD与商业化方案/A_B实验方案.md",
    "02_流程图与状态机/端到端流程图与状态机.md", "02_流程图与状态机/端到端流程图.svg",
    "02_流程图与状态机/客户健康度与人工决策状态机.svg",
    "03_数据与模拟资产/cs_ai_sim.db", "03_数据与模拟资产/数据字典.md",
    "04_原型与Demo/客户成功AI助手_Demo.html", "04_原型与Demo/streamlit_app.py",
    "05_评测集与badcase/评测集.csv", "05_评测集与badcase/badcase表.csv",
    "06_指标看板与复盘/指标看板.html", "06_指标看板与复盘/指标复盘.md",
    "07_录屏脚本与演示物料/3分钟录屏脚本.md",
    "08_简历写法与面试考点/简历写法.md", "08_简历写法与面试考点/面试考点卡.md",
    "09_脚本与可复现环境/build_data.py", "09_脚本与可复现环境/build_analytics.py",
]
missing = [p for p in required if not (ROOT / p).exists()]
chk("交付清单完整(缺失数)", len(missing), 0)
if missing:
    print("MISSING:", missing)

passed = sum(1 for c in checks if c["ok"])
print(f"\nTOTAL {passed}/{len(checks)} PASS")
con.close()
raise SystemExit(0 if passed == len(checks) else 1)
