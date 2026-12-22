# -*- coding: utf-8 -*-
"""生成离线可点 Demo HTML、指标看板 HTML 与 matplotlib PNG 图表。"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(r"D:\SaaS个人项目\06_客户成功AI助手与订阅商业化")
DEMO_DIR = ROOT / "04_原型与Demo"
DASH_DIR = ROOT / "06_指标看板与复盘"
CHART_DIR = DASH_DIR / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

# 中文字体
for candidate in ["Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC"]:
    if any(candidate in f.name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [candidate]
        break
plt.rcParams["axes.unicode_minus"] = False

data = json.loads((DEMO_DIR / "demo_data.json").read_text(encoding="utf-8"))
dash = json.loads((DASH_DIR / "dashboard_data.json").read_text(encoding="utf-8"))
DATA_JSON = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
pct = lambda n: f"{n*100:.1f}%"


DEMO_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>客户成功 AI 助手与订阅商业化 · 可点 Demo</title>
<style>
:root{--bg:#f6f8fb;--card:#fff;--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;--blue:#2563eb;--teal:#0d9488;--amber:#d97706;--red:#dc2626;--green:#059669;--purple:#7c3aed}
*{box-sizing:border-box}body{margin:0;font-family:"Microsoft YaHei","PingFang SC",sans-serif;background:var(--bg);color:var(--ink);font-size:13px}
header{background:#0f172a;color:#fff;padding:18px 28px;display:flex;justify-content:space-between;align-items:center}
header h1{margin:0;font-size:18px}header small{color:#94a3b8}
.badge{display:inline-block;padding:3px 9px;border-radius:99px;font-size:11px;font-weight:600}
.b-sim{background:#fef3c7;color:#92400e}.b-high{background:#fee2e2;color:#991b1b}.b-mid{background:#ffedd5;color:#9a3412}.b-ok{background:#d1fae5;color:#065f46}.b-watch{background:#e0f2fe;color:#075985}
main{max-width:1400px;margin:0 auto;padding:18px 24px}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-bottom:16px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
.kpi .l{color:var(--muted);font-size:11px}.kpi .v{font-size:22px;font-weight:700;margin-top:4px}.kpi .d{font-size:11px;color:var(--teal);margin-top:3px}
nav{display:flex;gap:6px;margin-bottom:14px;flex-wrap:wrap}
nav button{border:1px solid var(--line);background:#fff;border-radius:8px;padding:9px 15px;cursor:pointer;font-size:13px;font-weight:600;color:var(--muted)}
nav button.on{background:var(--blue);color:#fff;border-color:var(--blue)}
.panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px;display:none}
.panel.on{display:block}
.controls{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px;align-items:center}
input,select{border:1px solid var(--line);border-radius:7px;padding:7px 10px;font-size:13px;background:#fff}
table{width:100%;border-collapse:collapse;font-size:12px}
th,td{padding:8px 9px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{background:#f8fafc;color:#475569;font-weight:600;position:sticky;top:0}
tr:hover td{background:#f1f5f9;cursor:pointer}
td.num,th.num{text-align:right}
.grid2{display:grid;grid-template-columns:1.35fr 1fr;gap:16px}
.detail{border:1px solid var(--line);border-radius:10px;padding:14px;background:#fcfdff}
.dimrow{display:flex;align-items:center;gap:8px;margin:7px 0}
.dimrow .name{width:130px;color:#475569}
.bar{flex:1;height:9px;background:#e2e8f0;border-radius:99px;overflow:hidden}
.bar i{display:block;height:100%;background:linear-gradient(90deg,#0d9488,#2563eb)}
.dimrow .val{width:42px;text-align:right;font-weight:600}
pre{background:#f8fafc;border:1px solid var(--line);border-radius:8px;padding:10px;overflow:auto;max-height:200px;font-size:11px;white-space:pre-wrap}
.btn{border:0;border-radius:7px;padding:7px 12px;cursor:pointer;font-size:12px;font-weight:600;color:#fff}
.btn-a{background:var(--green)}.btn-r{background:var(--muted)}.btn-d{background:var(--amber)}.btn-p{background:var(--blue)}
.btn:disabled{opacity:.5;cursor:not-allowed}
.log{background:#f8fafc;border:1px solid var(--line);border-radius:8px;padding:10px;max-height:160px;overflow:auto;font-size:11.5px;color:#334155}
.plans{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.plan{border:1px solid var(--line);border-radius:10px;padding:14px;background:#fff}
.plan h3{margin:0 0 6px;font-size:15px}.plan .price{font-size:22px;font-weight:700;color:var(--blue)}
.plan ul{padding-left:18px;margin:8px 0;color:#475569;line-height:1.8}
.calc{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;align-items:end;margin-top:14px}
.calc label{display:block;font-size:11px;color:var(--muted);margin-bottom:4px}
.calc input{width:100%}
.note{font-size:11px;color:var(--muted);margin-top:10px;line-height:1.6}
</style></head><body>
<header><div><h1>客户成功 AI 助手与订阅商业化 · 可点 Demo</h1><small>项目6 · 离线可运行 · 100% 模拟客户数据</small></div>
<div><span class="badge b-sim">SIMULATION / 自测</span> <span class="badge b-ok">人工决策强制</span></div></header>
<main>
<div class="kpis" id="kpis"></div>
<nav>
<button class="on" data-tab="health">① 健康度分层</button>
<button data-tab="alerts">② 流失预警 & 人工决策</button>
<button data-tab="qbr">③ QBR 价值报告草稿</button>
<button data-tab="leads">④ 增购线索</button>
<button data-tab="pricing">⑤ 定价 / 成本 / A-B 配置</button>
</nav>
<section class="panel on" id="health">
 <div class="controls">
  <input id="q" placeholder="搜索客户名 / ID" style="width:210px">
  <select id="fTier"><option value="">全部分层</option><option>健康</option><option>关注</option><option>风险</option><option>危急</option></select>
  <select id="fPlan"><option value="">全部套餐</option><option>Trial</option><option>Growth</option><option>Scale</option><option>Enterprise</option></select>
  <select id="fAlert"><option value="">全部预警</option><option value="高危">高危</option><option value="中危">中危</option><option value="无">无预警</option></select>
  <span id="cnt" style="color:#64748b"></span>
 </div>
 <div class="grid2">
  <div style="max-height:620px;overflow:auto;border:1px solid var(--line);border-radius:10px">
   <table><thead><tr><th>客户</th><th>套餐</th><th>CSM</th><th class="num">健康分</th><th>分层</th><th class="num">2周趋势</th><th class="num">到期天数</th><th>预警</th><th class="num">MRR</th></tr></thead><tbody id="tb"></tbody></table>
  </div>
  <div class="detail" id="detail"></div>
 </div>
</section>
<section class="panel" id="alerts">
 <div class="controls"><select id="fLevel"><option value="">全部等级</option><option>高危</option><option>中危</option></select><span class="note">每条预警附 rule_id 与证据数值；AI 仅给建议，人工决定是否触达。</span></div>
 <div class="grid2">
  <div style="max-height:620px;overflow:auto;border:1px solid var(--line);border-radius:10px">
   <table><thead><tr><th>客户</th><th>等级</th><th>命中规则</th><th>证据摘要</th><th>人工决策</th></tr></thead><tbody id="alertTb"></tbody></table>
  </div>
  <div class="detail" id="alertDetail"><p class="note">点击左侧任意预警查看 AI 建议与人工决策面板。</p></div>
 </div>
</section>
<section class="panel" id="qbr">
 <div class="controls"><select id="qbrSel"></select><span class="note">模拟 AI 模板草稿 · 必须经 CSM 人工复核后方可对客发送</span></div>
 <div class="detail" id="qbrBox"></div>
</section>
<section class="panel" id="leads">
 <div class="controls"><select id="fLead"><option value="">全部规则</option><option>R-U01</option><option>R-U02</option><option>R-U03</option><option>R-U04</option></select><span id="leadCnt" class="note"></span></div>
 <div style="max-height:620px;overflow:auto;border:1px solid var(--line);border-radius:10px">
  <table><thead><tr><th>客户</th><th>规则</th><th>线索类型</th><th class="num">预估 MRR 增量</th><th class="num">置信度</th><th>触发证据</th><th>状态</th></tr></thead><tbody id="leadTb"></tbody></table>
 </div>
</section>
<section class="panel" id="pricing">
 <div class="plans" id="plans"></div>
 <div class="grid2" style="margin-top:16px">
  <div class="detail"><h3 style="margin-top:0">单次生成成本拆解（¥/次）</h3><table><thead><tr><th>成本项</th><th class="num">基线</th><th class="num">优化后</th><th>说明</th></tr></thead><tbody id="costTb"></tbody></table>
   <div class="calc">
    <div><label>月生成量（次）</label><input id="cGen" type="number" value="125651"></div>
    <div><label>单次成本（¥）</label><input id="cUnit" type="number" step="0.01" value="0.28"></div>
    <div><label>固定基础设施（¥/月）</label><input id="cFix" type="number" value="55000"></div>
    <div><label>MRR（¥/月）</label><input id="cMrr" type="number" value="375050"></div>
   </div>
   <p class="note" id="calcOut"></p>
  </div>
  <div class="detail"><h3 style="margin-top:0">A/B 实验配置（模拟）</h3><div id="abBox"></div></div>
 </div>
</section>
<p class="note">数据口径：seed=20261222，评估日 2026-12-21；120 家合成客户（24 试用 + 96 付费）；未接入真实 CRM/计费/工单/邮件/企微/LLM。所有「发送」仅为本地模拟状态变更。</p>
</main>
<script>
const DATA = __DATA__;
const C = DATA.customers, A = DATA.alerts, L = DATA.leads, Q = DATA.qbr_drafts, T = DATA.touchpoints;
const M = DATA.metrics;
const byId = Object.fromEntries(C.map(c=>[c.customer_id,c]));
const tpByCid = Object.fromEntries(T.map(t=>[t.customer_id,t]));
const state = {decisions:{}, qbrReview:{}, audit:[]};
const fmt = n => Number(n).toLocaleString('zh-CN',{maximumFractionDigits:1});
const pct = n => (n*100).toFixed(1)+'%';
function badge(t){const cls=t==='高危'?'b-high':t==='中危'?'b-mid':t==='健康'?'b-ok':'b-watch';return `<span class="badge ${cls}">${t}</span>`;}
function initKpis(){
 const hi=C.filter(c=>c.alert_level==='高危').length, al=C.filter(c=>c.alert_level!=='无').length;
 const k=[['模拟客户数',C.length,'24 试用 + 96 付费'],['预警命中客户',al,`其中高危 ${hi} 家`],
 ['增购线索',L.length,'全部待 CSM 复核'],['模拟优化后 MRR','¥'+fmt(M.optimized.mrr),'ARPU ¥'+fmt(M.optimized.arpu)],
 ['模拟毛利率',pct(M.optimized.gross_margin),'基线 '+pct(M.baseline.gross_margin)],
 ['预警召回率',pct(M.confusion_matrix.recall),'基线 '+pct(M.baseline.alert_recall)]];
 document.getElementById('kpis').innerHTML=k.map(x=>`<div class="kpi"><div class="l">${x[0]}</div><div class="v">${x[1]}</div><div class="d">${x[2]}</div></div>`).join('');
}
function spark(arr){const w=260,h=54,mn=Math.min(...arr)-5,mx=Math.max(...arr)+5;
 const pts=arr.map((v,i)=>`${(i/(arr.length-1)*w).toFixed(1)},${(h-(v-mn)/(mx-mn)*(h-8)-4).toFixed(1)}`).join(' ');
 return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="background:#f8fafc;border-radius:6px"><polyline points="${pts}" fill="none" stroke="#2563eb" stroke-width="2"/></svg>`;}
function renderHealth(){
 const q=document.getElementById('q').value.trim().toLowerCase(), t=document.getElementById('fTier').value,
  p=document.getElementById('fPlan').value, a=document.getElementById('fAlert').value;
 const rows=C.filter(c=>(!q||c.name.toLowerCase().includes(q)||c.customer_id.toLowerCase().includes(q))&&(!t||c.tier===t)&&(!p||c.plan===p)&&(!a||c.alert_level===a));
 document.getElementById('cnt').textContent=`显示 ${rows.length} / ${C.length}`;
 document.getElementById('tb').innerHTML=rows.map(c=>`<tr data-id="${c.customer_id}">
 <td><b>${c.customer_id}</b> ${c.name}</td><td>${c.plan}</td><td>${c.csm_owner}</td>
 <td class="num"><b>${c.score}</b></td><td>${badge(c.tier)}</td>
 <td class="num" style="color:${c.trend_2w<=-3?'#dc2626':'#059669'}">${c.trend_2w>0?'+':''}${c.trend_2w}</td>
 <td class="num">${c.days_to_renewal}</td><td>${c.alert_level==='无'?'—':badge(c.alert_level)}</td><td class="num">¥${fmt(c.mrr)}</td></tr>`).join('');
 document.querySelectorAll('#tb tr').forEach(tr=>tr.onclick=()=>showDetail(tr.dataset.id));
 if(rows.length) showDetail(rows[0].customer_id);
}
function showDetail(id){
 const c=byId[id], ev=c.evidence;
 const dims=[['D1 活跃度 (30%)',c.d1],['D2 核心功能渗透 (30%)',c.d2],['D3 关键任务完成 (25%)',c.d3],['D4 工单情绪与到期 (15%)',c.d4]];
 document.getElementById('detail').innerHTML=`<h3 style="margin-top:0">${c.customer_id} · ${c.name}</h3>
 <p class="note">${c.plan} · ${c.csm_owner} · 续费日 ${c.renewal_date}（${c.days_to_renewal}天）· NPS=${c.nps??'试用'} · MRR ¥${fmt(c.mrr)}<br>
 综合健康分 <b style="font-size:18px;color:#2563eb">${c.score}</b> ${badge(c.tier)} · 2周趋势 ${c.trend_2w} · 预警 ${c.alert_level==='无'?'无':badge(c.alert_level)}</p>
 ${dims.map(d=>`<div class="dimrow"><span class="name">${d[0]}</span><span class="bar"><i style="width:${d[1]}%"></i></span><span class="val">${d[1]}</span></div>`).join('')}
 <p class="note" style="margin-top:12px"><b>12 周健康度走势</b></p>${spark(c.trend)}
 <p class="note"><b>命中规则：</b>${c.alert_rules.length?c.alert_rules.join(' / '):'无'}<br>
 <b>证据：</b>活跃席位占比 ${(ev.active_ratio*100).toFixed(0)}% · 核心调用占比 ${(ev.core_call_ratio*100).toFixed(0)}% · 覆盖模块 ${ev.modules_used}/4 · 任务完成率 ${(ev.task_done_rate*100).toFixed(0)}% · 负面工单 ${ev.neg_ticket_cnt_30d} · P0未关闭 ${ev.p0_open} · 到期 ${ev.days_to_renewal} 天<br>
 <b>模拟标注：</b>未干预流失真值=${c.churn_label}，干预后续费=${c.expanded?'增购+续费':'见outcomes'}</p>
 <details><summary style="cursor:pointer;color:#2563eb">查看 evidence_json</summary><pre>${JSON.stringify(ev,null,2)}</pre></details>`;
}
function renderAlerts(){
 const lv=document.getElementById('fLevel').value;
 const rows=C.filter(c=>c.alert_level!=='无'&&(!lv||c.alert_level===lv));
 document.getElementById('alertTb').innerHTML=rows.map(c=>`<tr data-id="${c.customer_id}">
 <td><b>${c.customer_id}</b> ${c.name}</td><td>${badge(c.alert_level)}</td><td>${c.alert_rules.join(', ')}</td>
 <td>健康分 ${c.score} · 活跃 ${(c.evidence.active_ratio*100).toFixed(0)}% · 到期 ${c.days_to_renewal}天</td>
 <td>${state.decisions[c.customer_id]||(tpByCid[c.customer_id]?tpByCid[c.customer_id].csm_decision:'待复核')}</td></tr>`).join('');
 document.querySelectorAll('#alertTb tr').forEach(tr=>tr.onclick=()=>showAlert(tr.dataset.id));
 if(rows.length) showAlert(rows[0].customer_id);
}
function showAlert(id){
 const c=byId[id], rules=A.filter(a=>a.customer_id===id), t=tpByCid[id];
 const cur=state.decisions[id]||(t?t.csm_decision:'待复核');
 document.getElementById('alertDetail').innerHTML=`<h3 style="margin-top:0">${id} · AI 建议与人工决策</h3>
 <p class="note">当前等级 ${badge(c.alert_level)} · 命中 ${c.alert_rules.join(', ')}</p>
 ${rules.map(r=>`<p class="note"><b>${r.rule_id}（${r.level}）</b>：${r.evidence}</p>`).join('')}
 <div class="detail" style="background:#fffbeb;border-color:#fde68a"><b>AI 草稿（模拟规则生成，非真实 LLM）</b><p class="note">${t?t.ai_draft:'—'}</p></div>
 <p><b>人工决策：</b><button class="btn btn-a" data-dec="采纳">采纳</button> <button class="btn btn-d" data-dec="延期">延期</button> <button class="btn btn-r" data-dec="驳回">驳回</button></p>
 <p class="note">当前状态：<b>${cur}</b>${t?' · 原理由：'+t.csm_reason:''}</p>
 <div class="log" id="auditBox">${state.audit.length?state.audit.slice(-6).map(x=>x).join('<br>'):'本地交互决策将记录在此（模拟审计日志）'}</div>`;
 document.querySelectorAll('#alertDetail button[data-dec]').forEach(b=>b.onclick=()=>{
   const d=b.dataset.dec; state.decisions[id]=d;
   state.audit.push(`[模拟审计 ${new Date().toLocaleTimeString('zh-CN')}] ${id} · 规则${c.alert_rules.join('/')} · CSM决策=${d} · 证据已复核 · 对外发送=仅模拟`);
   renderAlerts(); showAlert(id);
 });
}
function renderQbr(){
 const sel=document.getElementById('qbrSel');
 if(!sel.options.length) sel.innerHTML=Q.map(q=>`<option value="${q.draft_id}">${q.draft_id} · ${byId[q.customer_id].name}</option>`).join('');
 const q=Q.find(x=>x.draft_id===sel.value)||Q[0]; const rev=state.qbrReview[q.draft_id]||q.human_review_status;
 document.getElementById('qbrBox').innerHTML=`<h3 style="margin-top:0">${q.headline}</h3>
 <p><b>① 价值摘要：</b>${q.value_points}</p>
 <p><b>② 风险与证据：</b>${q.risk_points}</p>
 <p><b>③ 下一步建议：</b>${q.next_steps}</p>
 <p><b>④ 人工复核状态：</b>${rev}</p>
 <button class="btn btn-a" id="qOk">模拟复核通过</button> <button class="btn btn-r" id="qBack">退回修改</button>
 <p class="note">说明：QBR 为模板化规则草稿；真实 LLM 接入后仅替换文案生成器，证据字段与人工复核节点不变。</p>`;
 document.getElementById('qOk').onclick=()=>{state.qbrReview[q.draft_id]='HUMAN_APPROVED_DRAFT';renderQbr();};
 document.getElementById('qBack').onclick=()=>{state.qbrReview[q.draft_id]='RETURNED_BY_CSM';renderQbr();};
}
function renderLeads(){
 const f=document.getElementById('fLead').value;
 const rows=L.filter(l=>!f||l.rule_id===f);
 document.getElementById('leadCnt').textContent=`共 ${rows.length} 条，预估合计 MRR +¥${fmt(rows.reduce((s,l)=>s+l.est_mrr_uplift,0))}（未成交口径）`;
 document.getElementById('leadTb').innerHTML=rows.map(l=>`<tr><td><b>${l.customer_id}</b> ${byId[l.customer_id].name}</td><td>${l.rule_id}</td><td>${l.lead_type}</td>
 <td class="num">¥${fmt(l.est_mrr_uplift)}</td><td class="num">${(l.confidence*100).toFixed(0)}%</td><td>${l.evidence}</td><td>${l.status}</td></tr>`).join('');
}
function renderPricing(){
 document.getElementById('plans').innerHTML=DATA.pricing.map(p=>`<div class="plan"><h3>${p.name} <span class="badge b-watch">${p.plan}</span></h3>
  <div class="price">¥${fmt(p.price)}<span style="font-size:12px;color:#64748b">${p.price?'/月起':'/14天'}</span></div>
  <ul><li>席位：${p.seats}</li><li>月度点数：${p.credits}</li><li>API：${p.api}</li><li>付费墙：${p.paywall}</li><li>目标：${p.target}</li></ul></div>`).join('');
 const cm=DATA.cost_model;
 document.getElementById('costTb').innerHTML=cm.breakdown.map(b=>`<tr><td>${b.item}</td><td class="num">¥${b.baseline.toFixed(2)}</td><td class="num">¥${b.optimized.toFixed(2)}</td><td>${b.note}</td></tr>`).join('')
  +`<tr><td><b>合计</b></td><td class="num"><b>¥${cm.unit_cost_baseline.toFixed(2)}</b></td><td class="num"><b>¥${cm.unit_cost_optimized.toFixed(2)}</b></td><td>优化降本 ${(100*(1-cm.unit_cost_optimized/cm.unit_cost_baseline)).toFixed(1)}%</td></tr>`;
 const ab=M.ab;
 document.getElementById('abBox').innerHTML=Object.values(ab).filter(x=>typeof x==='object').map(x=>`<div class="detail" style="margin-bottom:10px">
  <b>${x.name}</b><p class="note">主指标：${x.primary_metric}（基线 ${pct(x.baseline)}，MDE +${(x.mde_abs*100).toFixed(1)}pp）<br>
  样本量：<b>每组 ${fmt(x.n_per_arm)}</b>（α=${x.alpha}, power=${x.power}）<br>护栏：${x.guardrails.join(' / ')}</p></div>`).join('')
  +`<p class="note">${ab.note}</p>`;
 const calc=()=>{const g=+document.getElementById('cGen').value,u=+document.getElementById('cUnit').value,
  f=+document.getElementById('cFix').value,m=+document.getElementById('cMrr').value;
  const cost=g*u+f, gm=(m-cost)/m*100, cg=1-u/cm.credit_price;
  document.getElementById('calcOut').innerHTML=`<b>实时试算：</b>月生成成本 ¥${fmt(g*u)} + 固定 ¥${fmt(f)} = ¥${fmt(cost)}；毛利率 <b>${gm.toFixed(1)}%</b>；点数单价 ¥${cm.credit_price} 下单次生成毛利率 ${(cg*100).toFixed(1)}%。${gm<70?' ⚠ 低于70%红线，需限流或调价。':''}`;};
 ['cGen','cUnit','cFix','cMrr'].forEach(id=>document.getElementById(id).oninput=calc); calc();
}
function bind(){
 document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('nav button').forEach(x=>x.classList.remove('on'));
  document.querySelectorAll('.panel').forEach(x=>x.classList.remove('on'));
  b.classList.add('on'); document.getElementById(b.dataset.tab).classList.add('on');
 });
 ['q','fTier','fPlan','fAlert'].forEach(id=>document.getElementById(id).oninput=renderHealth);
 document.getElementById('fLevel').onchange=renderAlerts;
 document.getElementById('fLead').onchange=renderLeads;
 document.getElementById('qbrSel').onchange=renderQbr;
}
initKpis(); bind(); renderHealth(); renderAlerts(); renderQbr(); renderLeads(); renderPricing();
</script></body></html>"""


def build_demo():
    html = DEMO_HTML.replace("__DATA__", DATA_JSON)
    (DEMO_DIR / "客户成功AI助手_Demo.html").write_text(html, encoding="utf-8")


def build_dashboard_html():
    b, o = dash["metrics"]["baseline"], dash["metrics"]["optimized"]
    cm = dash["metrics"]["confusion_matrix"]
    metric_rows = [
        ("预警召回率", "被提前预警的流失客户 / 流失客户总数", pct(b["alert_recall"]), pct(o["alert_recall"]), "+%.1fpp" % ((o["alert_recall"]-b["alert_recall"])*100)),
        ("60 天续费率", "到期60天内续费客户 / 到期客户", pct(b["renewal_rate_60d"]), pct(o["renewal_rate_60d"]), "+%.1fpp" % ((o["renewal_rate_60d"]-b["renewal_rate_60d"])*100)),
        ("试用转付费率", "14天窗口内付费试用 / 到期试用", pct(b["trial_to_paid"]), pct(o["trial_to_paid"]), "+%.1fpp" % ((o["trial_to_paid"]-b["trial_to_paid"])*100)),
        ("ARPU（¥/月）", "(基础MRR+增购MRR) / 付费客户数", "¥%.2f" % b["arpu"], "¥%.2f" % o["arpu"], "+%.1f%%" % ((o["arpu"]/b["arpu"]-1)*100)),
        ("毛利率", "(MRR−生成成本−固定基础设施) / MRR", pct(b["gross_margin"]), pct(o["gross_margin"]), "+%.1fpp" % ((o["gross_margin"]-b["gross_margin"])*100)),
        ("单次生成成本（¥）", "(推理+检索+存储分摊) / 生成次数", "¥%.2f" % b["unit_cost"], "¥%.2f" % o["unit_cost"], "−%.1f%%" % ((1-o["unit_cost"]/b["unit_cost"])*100)),
        ("NPS", "%推荐者(9-10) − %贬损者(0-6)", "%.1f" % b["nps"], "%.1f" % o["nps"], "+%.1f" % (o["nps"]-b["nps"])),
    ]
    rows = "".join("<tr><td><b>%s</b></td><td>%s</td><td class='num'>%s</td><td class='num'><b>%s</b></td><td class='num' style='color:#059669'>%s</td></tr>" % r for r in metric_rows)
    tiers = "".join("<tr><td>%s</td><td class='num'>%d</td></tr>" % (k, v) for k, v in dash["tier_dist"].items())
    rules = "".join("<tr><td>%s</td><td class='num'>%d</td></tr>" % (k, v) for k, v in dash["alert_rule_dist"].items())
    leads = "".join("<tr><td>%s</td><td class='num'>%d</td></tr>" % (k, v) for k, v in dash["lead_type_dist"].items())
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>指标看板与复盘｜项目6</title>
<style>body{{font-family:"Microsoft YaHei",sans-serif;background:#f6f8fb;color:#0f172a;margin:0;font-size:13px}}
header{{background:#0f172a;color:#fff;padding:18px 28px}}header h1{{margin:0;font-size:19px}}header small{{color:#94a3b8}}
main{{max-width:1280px;margin:0 auto;padding:20px}}h2{{font-size:16px;margin:22px 0 10px}}
.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.card{{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:14px}}
.card .l{{color:#64748b;font-size:11px}}.card .v{{font-size:22px;font-weight:700;margin-top:4px}}.card .d{{font-size:11px;color:#059669}}
.grid{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px}}.box{{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:14px}}
table{{width:100%;border-collapse:collapse;font-size:12px}}th,td{{padding:8px;border-bottom:1px solid #e2e8f0;text-align:left}}th{{background:#f8fafc}}
.num{{text-align:right}}.note{{color:#64748b;font-size:11px;line-height:1.7}}img{{width:100%;border:1px solid #e2e8f0;border-radius:8px}}
</style></head><body><header><h1>指标看板与复盘｜客户成功 AI 助手与订阅商业化</h1>
<small>seed=20261222 · 评估日 2026-12-21 · 全量模拟/自测数据 · 验证方式：verify.py + SQL 复算</small></header><main>
<div class="cards">
<div class="card"><div class="l">模拟客户总数</div><div class="v">120</div><div class="d">24 试用 + 96 付费</div></div>
<div class="card"><div class="l">预警召回率（优化后）</div><div class="v">{pct(cm['recall'])}</div><div class="d">基线 {pct(b['alert_recall'])} · TP={cm['TP']} FP={cm['FP']} FN={cm['FN']}</div></div>
<div class="card"><div class="l">60 天续费率（优化后）</div><div class="v">{pct(o['renewal_rate_60d'])}</div><div class="d">基线 {pct(b['renewal_rate_60d'])}</div></div>
<div class="card"><div class="l">模拟毛利率（优化后）</div><div class="v">{pct(o['gross_margin'])}</div><div class="d">单次生成成本 ¥{o['unit_cost']:.2f}</div></div>
</div>
<h2>1. 核心指标：优化前后对比（模拟/自测）</h2>
<div class="box"><table><thead><tr><th>指标</th><th>计算口径</th><th class="num">基线（无AI分层）</th><th class="num">优化后（AI+人机协同）</th><th class="num">变化</th></tr></thead><tbody>{rows}</tbody></table>
<p class="note">验证：同一 120 家模拟客户反事实推演，公共随机数 u_renew/u_exp/u_rescue 固定；SQL 复算见 <code>09_脚本与可复现环境/verify.py</code>。不可作为线上实验结论。</p></div>
<h2>2. 分层、预警与增购线索分布</h2>
<div class="grid">
<div class="box"><h3>健康度分层（120家）</h3><table><tbody>{tiers}</tbody></table><p class="note">权重 30/30/25/15，阈值 80/65/50</p></div>
<div class="box"><h3>预警规则命中次数</h3><table><tbody>{rules}</tbody></table><p class="note">共 114 条命中，覆盖 25 家客户</p></div>
<div class="box"><h3>增购线索规则命中</h3><table><tbody>{leads}</tbody></table><p class="note">共 81 条线索，R-U02 本期为 0（席位增长信号未触发）</p></div>
</div>
<h2>3. 可视化图表</h2>
<div class="grid"><div class="box"><img src="charts/01_metrics_before_after.png" alt="指标对比"></div>
<div class="box"><img src="charts/02_tier_and_rules.png" alt="分层与规则"></div>
<div class="box"><img src="charts/03_cost_and_confusion.png" alt="成本与混淆矩阵"></div></div>
<p class="note">图 1：基线 vs 优化后核心指标；图 2：健康度分层与预警/线索规则命中；图 3：单次生成成本拆解与预警混淆矩阵。</p>
</main></body></html>"""
    (DASH_DIR / "指标看板.html").write_text(html, encoding="utf-8")


def build_charts():
    b, o = dash["metrics"]["baseline"], dash["metrics"]["optimized"]
    cm = dash["metrics"]["confusion_matrix"]
    # 图1：核心指标对比（增长率/百分点统一以相对变化展示，另标注绝对值）
    labels = ["预警召回率", "60天续费率", "试用转付费", "毛利率", "NPS/100"]
    before = [b["alert_recall"]*100, b["renewal_rate_60d"]*100, b["trial_to_paid"]*100, b["gross_margin"]*100, b["nps"]]
    after = [o["alert_recall"]*100, o["renewal_rate_60d"]*100, o["trial_to_paid"]*100, o["gross_margin"]*100, o["nps"]]
    x = range(len(labels))
    plt.figure(figsize=(8, 4.2))
    plt.bar([i-0.18 for i in x], before, 0.36, label="基线", color="#94a3b8")
    plt.bar([i+0.18 for i in x], after, 0.36, label="优化后", color="#2563eb")
    for i in x:
        plt.text(i-0.18, before[i]+1.5, f"{before[i]:.1f}", ha="center", fontsize=8)
        plt.text(i+0.18, after[i]+1.5, f"{after[i]:.1f}", ha="center", fontsize=8)
    plt.xticks(list(x), labels, fontsize=9)
    plt.ylabel("百分值（NPS按/100缩放）")
    plt.title("核心指标：基线 vs 优化后（模拟/自测）")
    plt.legend(); plt.ylim(0, 105); plt.tight_layout()
    plt.savefig(CHART_DIR / "01_metrics_before_after.png", dpi=140); plt.close()

    # 图2：分层 + 规则命中
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2))
    t = dash["tier_dist"]
    axes[0].bar(list(t.keys()), list(t.values()), color=["#059669", "#0284c7", "#f97316", "#dc2626"])
    axes[0].set_title("客户健康度分层（120家）"); axes[0].set_ylabel("客户数")
    r = dash["alert_rule_dist"]
    axes[1].barh(list(r.keys()), list(r.values()), color="#0d9488")
    axes[1].set_title("流失预警规则命中次数"); axes[1].invert_yaxis()
    plt.tight_layout(); plt.savefig(CHART_DIR / "02_tier_and_rules.png", dpi=140); plt.close()

    # 图3：成本拆解 + 混淆矩阵
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2))
    bd = data["cost_model"]["breakdown"]
    names = [i["item"] for i in bd]
    base = [i["baseline"] for i in bd]
    opt = [i["optimized"] for i in bd]
    y = range(len(names))
    axes[0].barh([i-0.18 for i in y], base, 0.36, label="基线", color="#94a3b8")
    axes[0].barh([i+0.18 for i in y], opt, 0.36, label="优化后", color="#7c3aed")
    axes[0].set_yticks(list(y)); axes[0].set_yticklabels(names, fontsize=8); axes[0].invert_yaxis()
    axes[0].set_title("单次生成成本拆解（¥/次）"); axes[0].legend()
    mat = [[cm["TP"], cm["FN"]], [cm["FP"], cm["TN"]]]
    im = axes[1].imshow(mat, cmap="Blues")
    for i in range(2):
        for j in range(2):
            axes[1].text(j, i, str(mat[i][j]), ha="center", va="center", fontsize=14,
                         color="white" if mat[i][j] > 20 else "#0f172a")
    axes[1].set_xticks([0, 1]); axes[1].set_xticklabels(["预警", "未预警"])
    axes[1].set_yticks([0, 1]); axes[1].set_yticklabels(["实际流失", "未流失"])
    axes[1].set_title(f"预警混淆矩阵（召回 {cm['recall']*100:.1f}%）")
    plt.colorbar(im, ax=axes[1], fraction=0.046)
    plt.tight_layout(); plt.savefig(CHART_DIR / "03_cost_and_confusion.png", dpi=140); plt.close()


if __name__ == "__main__":
    build_demo()
    build_dashboard_html()
    build_charts()
    print("Built demo + dashboard + charts")
