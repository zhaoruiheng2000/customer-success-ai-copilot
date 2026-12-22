# -*- coding: utf-8 -*-
"""生成项目6流程图与状态机 SVG（无外部依赖）。"""
from pathlib import Path

ROOT = Path(r"D:\SaaS个人项目\06_客户成功AI助手与订阅商业化")
OUT = ROOT / "02_流程图与状态机"
OUT.mkdir(parents=True, exist_ok=True)

FONT = "Microsoft YaHei, PingFang SC, sans-serif"


def box(x, y, w, h, title, subtitle="", fill="#FFFFFF", stroke="#334155", tc="#0F172A", sc="#64748B"):
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>']
    ty = y + (h / 2 - 8 if subtitle else h / 2 + 5)
    parts.append(f'<text x="{x+w/2}" y="{ty}" text-anchor="middle" font-family="{FONT}" font-size="14" font-weight="600" fill="{tc}">{title}</text>')
    if subtitle:
        parts.append(f'<text x="{x+w/2}" y="{ty+19}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{sc}">{subtitle}</text>')
    return "\n".join(parts)


def arrow(x1, y1, x2, y2, label="", color="#475569", dashed=False):
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    s = [f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.8"{dash} marker-end="url(#arr)"/>']
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 8
        s.append(f'<text x="{mx}" y="{my}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{color}">{label}</text>')
    return "\n".join(s)


def svg_wrap(w, h, body, title):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<defs>
  <marker id="arr" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto">
    <path d="M0,0 L9,4.5 L0,9 z" fill="#475569"/>
  </marker>
</defs>
<rect width="{w}" height="{h}" fill="#F8FAFC"/>
<text x="32" y="38" font-family="{FONT}" font-size="20" font-weight="700" fill="#0F172A">{title}</text>
<text x="32" y="58" font-family="{FONT}" font-size="11" fill="#64748B">项目6 · 全量模拟/自测数据 · AI输出为规则引擎+模板生成 · 人工决策节点强制</text>
{body}
</svg>'''


def build_flow():
    parts = []
    # lanes
    lanes = [
        (80, 150, "① 数据采集（本地 Mock）", "#EFF6FF", "#BFDBFE"),
        (260, 220, "② AI 规则引擎（模拟输出）", "#F0FDFA", "#99F6E4"),
        (510, 180, "③ CSM 人工决策（强制）", "#FFFBEB", "#FDE68A"),
        (720, 160, "④ 模拟触达与结果回写", "#F5F3FF", "#DDD6FE"),
    ]
    for y, h, label, fill, stroke in lanes:
        parts.append(f'<rect x="30" y="{y}" width="1140" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1"/>')
        parts.append(f'<text x="46" y="{y+22}" font-family="{FONT}" font-size="12" font-weight="700" fill="#334155">{label}</text>')

    # lane 1
    parts.append(box(60, 112, 320, 60, "周度用量 / 功能 / 关键任务", "weekly_usage · feature_usage"))
    parts.append(box(430, 112, 320, 60, "工单情绪 / 点数额度流水", "tickets · credit_ledger"))
    parts.append(box(800, 112, 320, 60, "客户合同 / 套餐 / NPS", "customers · subscriptions"))
    for x in (220, 590, 960):
        parts.append(arrow(x, 172, x, 202))

    # lane 2
    parts.append(box(60, 202, 235, 62, "4 维健康度评分", "D1 30% / D2 30% / D3 25% / D4 15%", "#FFFFFF", "#0D9488"))
    parts.append(box(330, 202, 235, 62, "4 档分层", "健康 / 关注 / 风险 / 危急", "#FFFFFF", "#0D9488"))
    parts.append(box(600, 202, 250, 62, "预警 R-C01~C05 / 增购 R-U01~U04", "命中规则 + 可解释证据链", "#FFFFFF", "#0D9488"))
    parts.append(box(885, 202, 235, 62, "AI 建议 + QBR 草稿", "DRAFT_PENDING_HUMAN", "#FFFFFF", "#0D9488"))
    parts.append(arrow(295, 233, 330, 233))
    parts.append(arrow(565, 233, 600, 233))
    parts.append(arrow(850, 233, 885, 233))

    # lane 3
    parts.append(box(120, 280, 250, 66, "人工决策节点 1", "CSM 复核证据", "#FEF3C7", "#D97706"))
    parts.append(box(430, 280, 250, 66, "采纳 / 驳回 / 延期", "写入 csm_decision + csm_reason", "#FEF3C7", "#D97706"))
    parts.append(box(740, 280, 280, 66, "人工决策节点 2", "CSM 主管审批对客草稿", "#FEF3C7", "#D97706"))
    parts.append(arrow(1002, 264, 245, 280, "提交建议"))
    parts.append(arrow(370, 313, 430, 313))
    parts.append(arrow(680, 313, 740, 313))

    # lane 4
    parts.append(box(90, 740, 260, 60, "模拟触达", "SIMULATED_SENT / DRAFT_ONLY", "#FFFFFF", "#7C3AED"))
    parts.append(box(405, 740, 270, 60, "结果回写 outcomes", "续费 / 增购 / 流失 / 无响应", "#FFFFFF", "#7C3AED"))
    parts.append(box(730, 740, 300, 60, "评测集与 badcase 回流", "规则迭代 · 混淆矩阵 · 复盘", "#FFFFFF", "#7C3AED"))
    parts.append(arrow(880, 346, 220, 740, "审批通过"))
    parts.append(arrow(350, 770, 405, 770))
    parts.append(arrow(675, 770, 730, 770))

    # side: degradation & audit
    parts.append(f'<rect x="30" y="500" width="540" height="210" rx="12" fill="#FEF2F2" stroke="#FECACA"/>')
    parts.append(f'<text x="48" y="526" font-family="{FONT}" font-size="13" font-weight="700" fill="#991B1B">⑤ 失败降级（禁止静默通过）</text>')
    deg = [
        "数据缺失 >7 天 → 用最近周快照 + 标记 STALE_DATA，禁止自动升级高危",
        "工单情绪缺失 → D4 仅计到期风险，置信度 −20%，禁止推断负面",
        "规则引擎异常 → 冻结评分，输出人工排查清单，禁止清空历史分",
        "渠道不可用 → 状态 DRAFT_ONLY，仅保留草稿，禁止跳过审批",
        "点数账本不平 → 停止增购线索，触发对账，禁止自动扣费/停服",
    ]
    for i, line in enumerate(deg):
        parts.append(f'<text x="48" y="{554 + i*30}" font-family="{FONT}" font-size="11.5" fill="#7F1D1D">• {line}</text>')
    parts.append(arrow(177, 264, 177, 500, "", "#DC2626", True))

    parts.append(f'<rect x="600" y="500" width="570" height="210" rx="12" fill="#F1F5F9" stroke="#CBD5E1"/>')
    parts.append(f'<text x="618" y="526" font-family="{FONT}" font-size="13" font-weight="700" fill="#1E293B">⑥ 权限与审计（180 天留痕）</text>')
    audit = [
        "角色：CSM（本客户读写决策）/ CSM_LEAD（全量+审批）/ ADMIN（改权重定价）",
        "AI 引擎权限：只读数据 + 写评分与草稿；严禁写决策、审批、改价、对外发送",
        "审计字段：actor · action · customer_id · rule_id · before/after · evidence_json",
        "规则变更须在 holdout 集回归；高危预警触达前强制人工复核",
        "本项目所有触达为模拟日志，无真实客户、无真实 LLM、无真实扣费",
    ]
    for i, line in enumerate(audit):
        parts.append(f'<text x="618" y="{554 + i*30}" font-family="{FONT}" font-size="11.5" fill="#334155">• {line}</text>')
    parts.append(arrow(1002, 346, 1002, 500, "", "#475569", True))

    (OUT / "端到端流程图.svg").write_text(svg_wrap(1200, 830, "\n".join(parts), "端到端业务流程图"), encoding="utf-8")


def build_state():
    parts = []
    nodes = [
        (60, 110, 160, 56, "待评估", "新周期/建档", "#F1F5F9", "#64748B"),
        (300, 90, 160, 56, "健康 ≥80", "增购/QBR", "#ECFDF5", "#059669"),
        (300, 200, 160, 56, "关注 65-79", "双周回访", "#FFFBEB", "#D97706"),
        (300, 310, 160, 56, "风险 50-64", "挽救计划", "#FFF7ED", "#EA580C"),
        (300, 420, 160, 56, "危急 <50", "48h 人工复核", "#FEF2F2", "#DC2626"),
        (600, 150, 170, 56, "人工决策中", "采纳/驳回/延期", "#FEF3C7", "#D97706"),
        (600, 290, 170, 56, "模拟触达", "SIMULATED_SENT", "#F5F3FF", "#7C3AED"),
        (600, 430, 170, 56, "结果回写", "续费/增购/流失", "#EFF6FF", "#2563EB"),
        (860, 430, 120, 56, "已增购", "新套餐生效", "#ECFDF5", "#059669"),
        (860, 520, 120, 56, "已流失", "到期未续费", "#FEF2F2", "#DC2626"),
    ]
    for x, y, w, h, t, s, f, st in nodes:
        parts.append(box(x, y, w, h, t, s, f, st))
    # transitions
    parts.append(arrow(220, 132, 300, 118, "≥80"))
    parts.append(arrow(220, 138, 300, 222, "65-79"))
    parts.append(arrow(220, 145, 300, 332, "50-64"))
    parts.append(arrow(220, 152, 300, 442, "<50"))
    parts.append(arrow(380, 146, 380, 200, "下降"))
    parts.append(arrow(380, 256, 380, 310, "命中C03-C05"))
    parts.append(arrow(380, 366, 380, 420, "命中C01/C02"))
    parts.append(arrow(460, 448, 600, 178, "强制人工复核"))
    parts.append(arrow(685, 206, 685, 290, "主管审批通过"))
    parts.append(arrow(685, 346, 685, 430, "回写"))
    parts.append(arrow(770, 458, 860, 458, "增购"))
    parts.append(arrow(770, 486, 860, 534, "流失"))
    parts.append(f'<rect x="40" y="610" width="940" height="96" rx="10" fill="#F8FAFC" stroke="#CBD5E1"/>')
    parts.append(f'<text x="58" y="638" font-family="{FONT}" font-size="12" font-weight="700" fill="#334155">状态机硬约束</text>')
    parts.append(f'<text x="58" y="662" font-family="{FONT}" font-size="11.5" fill="#475569">1. 危急 → 模拟触达 必须经「人工决策中」且写入 csm_decision；无 csm_decision 不得进入触达队列。</text>')
    parts.append(f'<text x="58" y="685" font-family="{FONT}" font-size="11.5" fill="#475569">2. 驳回/延期分支写回 outcomes；延期到复查日自动回到「人工决策中」，不自动升级预警等级。</text>')
    (OUT / "客户健康度与人工决策状态机.svg").write_text(svg_wrap(1000, 730, "\n".join(parts), "客户健康度与人工决策状态机"), encoding="utf-8")


if __name__ == "__main__":
    build_flow()
    build_state()
    print("SVG diagrams written:", [p.name for p in OUT.glob("*.svg")])
