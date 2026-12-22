# -*- coding: utf-8 -*-
"""项目6 Streamlit 版本地看板（与离线 HTML Demo 同源 demo_data.json）。

运行：streamlit run "D:\SaaS个人项目\06_客户成功AI助手与订阅商业化\04_原型与Demo\streamlit_app.py"
"""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

HERE = Path(__file__).parent
D = json.loads((HERE / "demo_data.json").read_text(encoding="utf-8"))
C = D["customers"]
M = D["metrics"]

st.set_page_config(page_title="客户成功 AI 助手与订阅商业化", layout="wide")
st.title("客户成功 AI 助手与订阅商业化 · 本地看板")
st.caption("全量模拟/自测数据 · seed=20261222 · 无真实客户与真实 LLM · AI 建议需人工决策")

b, o = M["baseline"], M["optimized"]
cols = st.columns(6)
for col, (label, val) in zip(cols, [
    ("模拟客户", len(C)), ("预警客户", sum(1 for c in C if c["alert_level"] != "无")),
    ("增购线索", len(D["leads"])), ("优化后 MRR", f"¥{o['mrr']:,.0f}"),
    ("优化后毛利率", f"{o['gross_margin']*100:.1f}%"), ("预警召回率", f"{M['confusion_matrix']['recall']*100:.1f}%"),
]):
    col.metric(label, val)

tab = st.tabs(["健康度分层", "流失预警", "QBR 草稿", "增购线索", "定价与 A/B"])
df = pd.DataFrame([{
    "客户ID": c["customer_id"], "客户": c["name"], "套餐": c["plan"], "CSM": c["csm_owner"],
    "健康分": c["score"], "分层": c["tier"], "2周趋势": c["trend_2w"],
    "到期天数": c["days_to_renewal"], "预警": c["alert_level"], "规则": ",".join(c["alert_rules"]),
    "MRR": c["mrr"],
} for c in C])

with tab[0]:
    st.dataframe(df, use_container_width=True, height=560)
    cid = st.selectbox("查看客户四维证据", [c["customer_id"] for c in C])
    c = next(x for x in C if x["customer_id"] == cid)
    st.bar_chart({"D1活跃度": c["d1"], "D2功能渗透": c["d2"], "D3关键任务": c["d3"], "D4情绪与到期": c["d4"]})
    st.json(c["evidence"])

with tab[1]:
    alert_df = df[df["预警"] != "无"]
    st.dataframe(alert_df, use_container_width=True, height=420)
    cid = st.selectbox("人工决策客户", alert_df["客户ID"].tolist())
    t = next((x for x in D["touchpoints"] if x["customer_id"] == cid), None)
    if t:
        st.info(t["ai_draft"])
        dec = st.radio("CSM 决策（人工节点）", ["采纳", "驳回", "延期"], horizontal=True)
        reason = st.text_input("决策理由", value=t["csm_reason"])
        st.write(f"模拟留痕：{cid} · {dec} · {reason} · 发送状态={t['send_status']}（仅本地模拟）")

with tab[2]:
    for q in D["qbr_drafts"]:
        with st.expander(q["headline"]):
            st.write("**价值摘要**：", q["value_points"])
            st.write("**风险与证据**：", q["risk_points"])
            st.write("**下一步建议**：", q["next_steps"])
            st.caption(q["human_review_status"] + " · 必须人工复核后对客发送")

with tab[3]:
    st.dataframe(pd.DataFrame(D["leads"]), use_container_width=True, height=520)

with tab[4]:
    st.dataframe(pd.DataFrame(D["pricing"]), use_container_width=True)
    st.subheader("成本拆解（¥/次）")
    st.dataframe(pd.DataFrame(D["cost_model"]["breakdown"]), use_container_width=True)
    st.subheader("A/B 实验配置")
    st.json(M["ab"])
