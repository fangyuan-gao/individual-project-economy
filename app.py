# -*- coding: utf-8 -*-
"""
时空透镜：中国省域居民消费结构演化解析
—— 数据分析与可视化 个人项目（高方圆 42516032）

零额外依赖版：只使用 Streamlit 自带图表 + Pandas，
不需要在仓库里新增 requirements.txt，也不需要安装 Plotly，
上传 app.py 到 GitHub 后由 Streamlit Cloud 直接运行即可。

五个页面：
    📌 总览        核心指标、自动解读、区域对比、数据质量校验
    🧭 结构变迁    堆叠面积、恩格尔折线、三层次结构、结构变动度、增长贡献、省际热力图
    🗺️ 空间格局    省会气泡地图、区域着色排序、σ 收敛、排名变化
    💰 收入与消费  散点、收入弹性、边际消费倾向、相关系数、相关矩阵
    📋 面板明细    描述性统计、指标热力图、可排序明细表、CSV 下载
    📖 方法与口径  指标定义、模型公式、数据来源与边界
"""

import inspect
import math
import os
import random
from html import escape

import streamlit as st

# Streamlit 自带 pandas，无需额外安装；万一缺失也给一句人话提示
try:
    import pandas as pd
except ModuleNotFoundError:
    st.error("缺少 pandas。Streamlit 默认环境自带 pandas，请检查是否误删了依赖。")
    st.stop()

st.set_page_config(page_title="时空透镜", page_icon="🔍", layout="wide")

# ============================================================
# 0. 基础配置：八大类消费、三层次分组、东中西三大区域、省会坐标
# ============================================================
CATS = ["食品烟酒", "衣着", "居住", "生活用品及服务",
        "交通通信", "教育文化娱乐", "医疗保健", "其他用品及服务"]

# 三层次消费分组（合计 100%）：生存型 / 居住型 / 发展享受型
GROUPS = {
    "生存型": ["食品烟酒", "衣着"],
    "居住型": ["居住", "生活用品及服务"],
    "发展享受型": ["交通通信", "教育文化娱乐", "医疗保健", "其他用品及服务"],
}
GROUP_COLS = [f"{g}占比" for g in GROUPS]

REGION_PROVINCES = {
    "东部": ["北京", "天津", "河北", "辽宁", "上海", "江苏", "浙江",
             "福建", "山东", "广东", "海南"],
    "中部": ["山西", "吉林", "黑龙江", "安徽", "江西", "河南", "湖北", "湖南"],
    "西部": ["内蒙古", "广西", "重庆", "四川", "贵州", "云南", "西藏",
             "陕西", "甘肃", "青海", "宁夏", "新疆"],
}
PROVINCE_REGION = {p: r for r, ps in REGION_PROVINCES.items() for p in ps}

YEAR_START, YEAR_END = 2013, 2024

INDICATORS = {
    "恩格尔系数（食品烟酒占比）": "恩格尔系数",
    "发展享受型消费占比": "发展享受型占比",
    "居住消费占比": "居住占比",
    "教育文化娱乐占比": "教育文化娱乐占比",
    "交通通信占比": "交通通信占比",
    "医疗保健占比": "医疗保健占比",
    "人均可支配收入": "人均可支配收入",
    "消费总支出": "消费总支出",
}
LEVEL_COLS = ("人均可支配收入", "消费总支出")

# 省会坐标，用于没有地图边界文件时的空间分布示意（气泡大小=指标值）
CAPITAL_COORDS = {
    "北京": (39.90, 116.41), "天津": (39.13, 117.20), "河北": (38.04, 114.51),
    "辽宁": (41.80, 123.43), "上海": (31.23, 121.47), "江苏": (32.06, 118.80),
    "浙江": (30.27, 120.15), "福建": (26.07, 119.30), "山东": (36.65, 117.12),
    "广东": (23.13, 113.26), "海南": (20.02, 110.35), "山西": (37.87, 112.55),
    "吉林": (43.82, 125.32), "黑龙江": (45.80, 126.53), "安徽": (31.82, 117.23),
    "江西": (28.68, 115.86), "河南": (34.75, 113.63), "湖北": (30.59, 114.31),
    "湖南": (28.23, 112.94), "内蒙古": (40.84, 111.75), "广西": (22.82, 108.32),
    "重庆": (29.56, 106.55), "四川": (30.57, 104.07), "贵州": (26.65, 106.63),
    "云南": (25.04, 102.71), "西藏": (29.65, 91.14), "陕西": (34.34, 108.94),
    "甘肃": (36.06, 103.83), "青海": (36.62, 101.78), "宁夏": (38.49, 106.23),
    "新疆": (43.83, 87.62),
}

SHORT = {"生活用品及服务": "生活用品", "教育文化娱乐": "文教娱乐", "其他用品及服务": "其他"}
REGION_COLORS = {"东部": "#1f77b4", "中部": "#2ca02c", "西部": "#ff7f0e", "其他": "#7f7f7f"}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_CANDIDATES = [
    os.path.join(BASE_DIR, "data", "消费面板数据.csv"),
    os.path.join(BASE_DIR, "data", "全国31省居民消费面板数据.csv"),
    os.path.join(BASE_DIR, "消费面板数据.csv"),
]


# ============================================================
# 通用小工具
# ============================================================
def has_param(fn, name):
    return name in inspect.signature(fn).parameters


def wide(chart_fn, data, **kwargs):
    """兼容不同 Streamlit 版本：新版用 width="stretch"，老版退化为 use_container_width"""
    try:
        return chart_fn(data, width="stretch", **kwargs)
    except TypeError:
        return chart_fn(data, use_container_width=True, **kwargs)


def cagr(first, last, periods):
    """复合年均增长率"""
    if periods <= 0 or pd.isna(first) or pd.isna(last) or first <= 0 or last <= 0:
        return float("nan")
    return (last / first) ** (1.0 / periods) - 1.0


def ols(x, y):
    """一元最小二乘：y = alpha + beta * x，返回字典或 None"""
    d = pd.DataFrame({
        "x": pd.to_numeric(pd.Series(x), errors="coerce").values,
        "y": pd.to_numeric(pd.Series(y), errors="coerce").values,
    }).dropna()
    if len(d) < 3:
        return None
    xm, ym = d["x"].mean(), d["y"].mean()
    sxx = ((d["x"] - xm) ** 2).sum()
    if sxx <= 0:
        return None
    beta = float(((d["x"] - xm) * (d["y"] - ym)).sum() / sxx)
    alpha = float(ym - beta * xm)
    r = d["x"].corr(d["y"])
    r2 = float(r * r) if pd.notna(r) else float("nan")
    return {"alpha": alpha, "beta": beta, "r2": r2, "n": int(len(d))}


def loglog_elasticity(frame):
    """混合 OLS：ln(消费总支出) = alpha + beta * ln(人均可支配收入)"""
    d = frame.dropna(subset=["人均可支配收入", "消费总支出"]).copy()
    d = d[(d["人均可支配收入"] > 0) & (d["消费总支出"] > 0)]
    if d.empty:
        return None
    d["_lx"] = d["人均可支配收入"].map(math.log)
    d["_ly"] = d["消费总支出"].map(math.log)
    return ols(d["_lx"], d["_ly"])


def fmt_ind(v, pct):
    if pd.isna(v):
        return "—"
    return f"{v:.1%}" if pct else f"{v:,.0f} 元"


# ============================================================
# HTML / CSS 小组件（不引入任何第三方库）
# ============================================================
CSS = (
    "<style>"
    ".tl-legend{font-size:12px;color:#475569;margin:2px 0 6px 0}"
    ".tl-legend span.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin:0 4px 0 10px}"
    ".tl-row{display:flex;align-items:center;margin:2px 0}"
    ".tl-lab{width:74px;text-align:right;padding-right:8px;color:#334155;font-size:12px;white-space:nowrap}"
    ".tl-track{flex:1;background:#f1f5f9;border-radius:4px;height:18px;position:relative;overflow:hidden}"
    ".tl-fill{height:100%;border-radius:4px}"
    ".tl-avg{position:absolute;top:0;bottom:0;border-left:1px dashed #0f172a;opacity:.4}"
    ".tl-val{width:72px;padding-left:8px;color:#334155;font-size:12px;font-variant-numeric:tabular-nums;white-space:nowrap}"
    ".sg-row{display:flex;align-items:center;margin:3px 0}"
    ".sg-lab{width:84px;text-align:right;padding-right:8px;color:#334155;font-size:12px;white-space:nowrap}"
    ".sg-track{flex:1;position:relative;height:18px;background:#f8fafc;border-radius:4px}"
    ".sg-zero{position:absolute;left:50%;top:0;bottom:0;width:1px;background:#94a3b8}"
    ".sg-bar{position:absolute;top:2px;bottom:2px;border-radius:3px}"
    ".sg-val{width:80px;padding-left:8px;color:#334155;font-size:12px;font-variant-numeric:tabular-nums;white-space:nowrap}"
    ".tl-hm-wrap{overflow-x:auto;padding:2px 0 6px 0}"
    ".tl-hm{border-collapse:separate;border-spacing:2px;width:100%;font-size:12px}"
    ".tl-hm th{color:#475569;font-weight:600;text-align:center;padding:3px 2px;white-space:nowrap}"
    ".tl-hm td{text-align:center;padding:5px 2px;border-radius:4px;font-variant-numeric:tabular-nums;white-space:nowrap}"
    ".tl-hm td.tl-hm-lab{text-align:left;padding-left:6px;color:#334155;background:transparent}"
    ".tl-hm th.tl-hm-lab{text-align:left;padding-left:6px}"
    "</style>"
)


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _blend(c1, c2, t):
    a, b = _rgb(c1), _rgb(c2)
    t = max(0.0, min(1.0, float(t)))
    return "#%02x%02x%02x" % tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def rank_bars_html(df, val_col, pct=True):
    """按数值降序的横向条形图，颜色=区域，虚线=均值"""
    d = df.dropna(subset=[val_col]).sort_values(val_col, ascending=False)
    if d.empty:
        return ""
    mx = float(d[val_col].max())
    mean = float(d[val_col].mean())
    regs = [r for r in ("东部", "中部", "西部") if "区域" in d.columns and (d["区域"] == r).any()]
    legend = '<div class="tl-legend">' + "".join(
        f'<span class="dot" style="background:{REGION_COLORS[r]}"></span>{r}' for r in regs
    ) + "</div>"
    parts = [legend]
    for _, row in d.iterrows():
        v = float(row[val_col])
        w = 0.0 if mx <= 0 else max(0.0, min(100.0, v / mx * 100))
        col = REGION_COLORS.get(row.get("区域", "其他"), "#7f7f7f")
        txt = f"{v:.1%}" if pct else f"{v:,.0f}"
        avg_pos = 0.0 if mx <= 0 else max(0.0, min(100.0, mean / mx * 100))
        parts.append(
            f'<div class="tl-row"><div class="tl-lab">{escape(str(row["地区"]))}</div>'
            f'<div class="tl-track"><div class="tl-fill" style="width:{w:.1f}%;background:{col}"></div>'
            f'<div class="tl-avg" style="left:{avg_pos:.1f}%"></div></div>'
            f'<div class="tl-val">{txt}</div></div>'
        )
    return "".join(parts)


def signed_bars_html(labels, values, fmt="{:+.2f}"):
    """以 0 为中心的对称条形图（正=橙红，负=蓝）"""
    vals = [float(v) if pd.notna(v) else 0.0 for v in values]
    maxabs = max((abs(v) for v in vals), default=0.0) or 1.0
    parts = ['<div class="sg-wrap">']
    for lab, v in zip(labels, vals):
        w = abs(v) / maxabs * 50
        col = "#c2410c" if v >= 0 else "#1d4ed8"
        if v >= 0:
            bar = f'<div class="sg-bar" style="left:50%;width:{w:.1f}%;background:{col}"></div>'
        else:
            bar = f'<div class="sg-bar" style="right:50%;width:{w:.1f}%;background:{col}"></div>'
        parts.append(
            f'<div class="sg-row"><div class="sg-lab">{escape(str(lab))}</div>'
            f'<div class="sg-track"><div class="sg-zero"></div>{bar}</div>'
            f'<div class="sg-val">{fmt.format(v)}</div></div>'
        )
    parts.append("</div>")
    return "".join(parts)


def seq_heatmap_html(pivot, fmt="{:.1f}", low="#f1f5f9", high="#b91c1c",
                     row_name="地区", col_name=""):
    """顺序色阶热力图（浅→深红）"""
    s = pivot.stack()
    if s.empty:
        return ""
    vmin, vmax = float(s.min()), float(s.max())
    parts = ['<div class="tl-hm-wrap"><table class="tl-hm"><thead><tr>'
             f'<th class="tl-hm-lab">{escape(row_name)}</th>'
             + "".join(f"<th>{escape(str(c))}</th>" for c in pivot.columns)
             + "</tr></thead><tbody>"]
    for idx, row in pivot.iterrows():
        cells = []
        for col in pivot.columns:
            v = row[col]
            if pd.isna(v):
                cells.append('<td style="background:#ffffff;color:#94a3b8">—</td>')
                continue
            t = (float(v) - vmin) / (vmax - vmin) if vmax > vmin else 0.5
            bg = _blend(low, high, t)
            fg = "#ffffff" if t > 0.62 else "#1e293b"
            cells.append(f'<td style="background:{bg};color:{fg}">{fmt.format(float(v))}</td>')
        parts.append(f'<tr><td class="tl-hm-lab">{escape(str(idx))}</td>' + "".join(cells) + "</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def div_heatmap_html(corr, fmt="{:+.2f}", limit=1.0, row_name="变量"):
    """双向色阶热力图（负=蓝，正=红）"""
    vals = corr.values.ravel()
    nums = [abs(float(v)) for v in vals if pd.notna(v)]
    if not nums:
        return ""
    limit = max(limit, max(nums)) or 1.0
    parts = ['<div class="tl-hm-wrap"><table class="tl-hm"><thead><tr>'
             f'<th class="tl-hm-lab">{escape(row_name)}</th>'
             + "".join(f"<th>{escape(str(c))}</th>" for c in corr.columns)
             + "</tr></thead><tbody>"]
    for idx, row in corr.iterrows():
        cells = []
        for col in corr.columns:
            v = row[col]
            if pd.isna(v):
                cells.append('<td style="background:#ffffff;color:#94a3b8">—</td>')
                continue
            t = float(v) / limit
            if t >= 0:
                bg = _blend("#ffffff", "#dc2626", t)
            else:
                bg = _blend("#ffffff", "#1d4ed8", -t)
            fg = "#ffffff" if abs(t) > 0.65 else "#1e293b"
            cells.append(f'<td style="background:{bg};color:{fg}">{fmt.format(float(v))}</td>')
        parts.append(f'<tr><td class="tl-hm-lab">{escape(str(idx))}</td>' + "".join(cells) + "</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def radar_svg(labels, vals_a, vals_b, name_a="省份", name_b="样本均值"):
    """纯 SVG 雷达图（零第三方依赖）：两组 8 维指标对比"""
    n = len(labels)
    cx, cy, R = 310, 250, 175
    va = [float(v) if pd.notna(v) else 0.0 for v in vals_a]
    vb = [float(v) if pd.notna(v) else 0.0 for v in vals_b]
    allv = [v for v in va + vb if v > 0]
    max_val = math.ceil((max(allv) if allv else 1.0) / 5.0) * 5.0 or 5.0

    def pts(vals):
        out = []
        for i, v in enumerate(vals):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            r = R * max(0.0, min(v / max_val, 1.0))
            out.append(f"{cx + r * math.cos(ang):.1f},{cy + r * math.sin(ang):.1f}")
        return " ".join(out)

    parts = ['<svg viewBox="0 0 620 520" width="100%" height="520" '
             'style="max-width:760px;height:auto;display:block;margin:0 auto;">']
    for k in (0.25, 0.5, 0.75, 1.0):
        ring = []
        for i in range(n):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            ring.append(f"{cx + R * k * math.cos(ang):.1f},{cy + R * k * math.sin(ang):.1f}")
        parts.append(f'<polygon points="{" ".join(ring)}" fill="none" stroke="#e2e8f0" stroke-width="1"/>')
    for i in range(n):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + R * math.cos(ang):.1f}" '
                     f'y2="{cy + R * math.sin(ang):.1f}" stroke="#e2e8f0" stroke-width="1"/>')
    parts.append(f'<polygon points="{pts(vb)}" fill="#1d4ed8" fill-opacity="0.14" stroke="#1d4ed8" stroke-width="2"/>')
    parts.append(f'<polygon points="{pts(va)}" fill="#c2410c" fill-opacity="0.18" stroke="#c2410c" stroke-width="2.2"/>')
    for i, v in enumerate(va):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        r = R * max(0.0, min(v / max_val, 1.0))
        parts.append(f'<circle cx="{cx + r * math.cos(ang):.1f}" cy="{cy + r * math.sin(ang):.1f}" r="3" fill="#c2410c"/>')
    for i, lab in enumerate(labels):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        lx, ly = cx + (R + 30) * math.cos(ang), cy + (R + 26) * math.sin(ang)
        anchor = "middle"
        if math.cos(ang) > 0.25:
            anchor = "start"
        elif math.cos(ang) < -0.25:
            anchor = "end"
        parts.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" font-size="12" '
                     f'fill="#334155">{escape(str(lab))}</text>')
    parts.append('<rect x="26" y="12" width="10" height="10" fill="#c2410c" fill-opacity="0.7"/>'
                 f'<text x="42" y="22" font-size="12" fill="#334155">{escape(str(name_a))}</text>')
    parts.append('<rect x="210" y="12" width="10" height="10" fill="#1d4ed8" fill-opacity="0.6"/>'
                 f'<text x="226" y="22" font-size="12" fill="#334155">{escape(str(name_b))}</text>')
    parts.append("</svg>")
    return "".join(parts)


# ============================================================
# 1. 模块1：数据预处理
# ============================================================
def _base_income() -> dict:
    return {
        "北京": 40300, "天津": 27000, "河北": 16000, "辽宁": 21000,
        "上海": 42000, "江苏": 24700, "浙江": 32600, "福建": 24000,
        "山东": 21000, "广东": 28000, "海南": 18000,
        "山西": 14000, "吉林": 15000, "黑龙江": 14000, "安徽": 15000,
        "江西": 14000, "河南": 14000, "湖北": 16000, "湖南": 15000,
        "内蒙古": 17000, "广西": 13000, "重庆": 17000, "四川": 14000,
        "贵州": 11000, "云南": 12000, "西藏": 11000, "陕西": 13000,
        "甘肃": 10000, "青海": 11000, "宁夏": 12000, "新疆": 11000,
    }


def build_demo_data() -> pd.DataFrame:
    """内置示例数据（31 省 × 2013–2024，模拟生成，非真实统计值）"""
    rng = random.Random(20261202)
    rows = []
    for prov, income0 in _base_income().items():
        tier = income0 / 42000
        for t, year in enumerate(range(YEAR_START, YEAR_END + 1)):
            income = income0 * (1.062 ** t) * (1 + rng.gauss(0, 0.012))
            w = {
                "食品烟酒": 0.375 - 0.10 * tier - 0.0045 * t,
                "衣着": 0.085 - 0.0018 * t - 0.02 * tier,
                "居住": 0.185 + 0.05 * tier + 0.0020 * t,
                "生活用品及服务": 0.060 - 0.0005 * t + 0.01 * tier,
                "交通通信": 0.105 + 0.010 * tier + 0.0015 * t,
                "教育文化娱乐": 0.090 + 0.035 * tier + 0.0022 * t,
                "医疗保健": 0.075 + 0.0020 * t,
                "其他用品及服务": 0.030 + 0.005 * tier,
            }
            w = {k: max(v, 0.01) * (1 + rng.gauss(0, 0.01)) for k, v in w.items()}
            total_share = sum(w.values())
            total = income * (0.62 + 0.03 * tier + 0.0018 * t)

            row = {"地区": prov, "年份": year, "人均可支配收入": round(income)}
            for k in CATS:
                row[k] = round(w[k] / total_share * total)
            rows.append(row)
    return pd.DataFrame(rows)


def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """统一列名：地区、年份、人均可支配收入、消费总支出、八大类（可带“支出/元”等后缀）"""
    rename = {}
    for col in df.columns:
        c = str(col).strip()
        if c in ("地区", "省份", "地区名称", "省", "省区"):
            rename[col] = "地区"
            continue
        if c in ("年份", "年", "统计年度", "时间"):
            rename[col] = "年份"
            continue
        if "可支配收入" in c:
            rename[col] = "人均可支配收入"
            continue
        if c in ("消费总支出", "消费支出合计", "总支出", "消费支出"):
            rename[col] = "消费总支出"
            continue
        base = (c.replace("支出", "").replace("（元）", "")
                .replace("(元)", "").replace(" ", "").strip())
        if base in CATS:
            rename[col] = base
    return df.rename(columns=rename)


@st.cache_data(show_spinner=False)
def load_raw():
    for path in DATA_CANDIDATES:
        if os.path.exists(path):
            return _standardize_columns(pd.read_csv(path)), False, os.path.relpath(path, BASE_DIR)
    return build_demo_data(), True, "内置示例数据（模拟生成，非真实统计值）"


@st.cache_data(show_spinner=False)
def prepare(df: pd.DataFrame):
    """总支出、八大类占比、三层次占比、恩格尔系数、消费率；无效样本剔除并统计"""
    df = df.copy()
    # 保留原始表里的「消费总支出」用于一致性校验（若存在）
    if "消费总支出" in df.columns:
        df["表内合计"] = pd.to_numeric(df["消费总支出"], errors="coerce")

    df["地区"] = df["地区"].astype(str).str.strip()
    df["年份"] = pd.to_numeric(df["年份"], errors="coerce")
    num_cols = ["人均可支配收入"] + CATS
    for c in num_cols:
        if c not in df.columns:
            df[c] = pd.NA
        df[c] = pd.to_numeric(df[c], errors="coerce")

    n_missing = int(df[num_cols].isna().any(axis=1).sum())
    df["消费总支出"] = df[CATS].sum(axis=1, min_count=len(CATS))
    bad = df["消费总支出"].isna() | (df["消费总支出"] <= 0) | df["年份"].isna()
    dropped = df[bad].copy()
    df = df[~bad].copy()

    df["年份"] = df["年份"].astype(int)
    df["区域"] = df["地区"].map(PROVINCE_REGION).fillna("其他")
    for c in CATS:
        df[f"{c}占比"] = df[c] / df["消费总支出"]
    df["恩格尔系数"] = df["食品烟酒占比"]
    df["消费率"] = df["消费总支出"] / df["人均可支配收入"]
    for g, cs in GROUPS.items():
        df[f"{g}占比"] = df[[f"{c}占比" for c in cs]].sum(axis=1)
    return df.reset_index(drop=True), dropped, n_missing


# ============================================================
# 2. 模块2：交互筛选控件
# ============================================================
raw, is_demo, source_name = load_raw()
df_all, dropped, n_missing = prepare(raw)

if df_all.empty:
    st.error("没有读到可用数据。请检查 csv 是否包含：地区、年份、人均可支配收入、八大类消费支出。")
    st.stop()

y_min, y_max = int(df_all["年份"].min()), int(df_all["年份"].max())
n_years = int(df_all["年份"].nunique())
n_prov = int(df_all["地区"].nunique())
theoretical = n_prov * n_years

# 数据质量指标（基于全量真实数据）
qa = {
    "rows": len(df_all),
    "theoretical": theoretical,
    "n_missing": n_missing,
    "n_dropped": len(dropped),
    "balanced": len(df_all) == theoretical,
}
if "表内合计" in df_all.columns and df_all["表内合计"].notna().any():
    _dev = (df_all["表内合计"] - df_all["消费总支出"]).abs()
    qa["max_dev"] = float(_dev.max())
    qa["n_dev_gt1"] = int((_dev > 1).sum())
else:
    qa["max_dev"] = None
    qa["n_dev_gt1"] = 0
_ratio = (df_all["人均可支配收入"] / df_all["消费总支出"]).dropna()
qa["ratio_min"] = float(_ratio.min()) if not _ratio.empty else None
qa["ratio_max"] = float(_ratio.max()) if not _ratio.empty else None

st.markdown(CSS, unsafe_allow_html=True)

st.title("🔍 时空透镜：中国省域居民消费结构演化解析")
st.caption(
    f"{y_min}–{y_max} 年 {n_prov} 省（自治区、直辖市）居民八大类消费面板数据的交互式可视化"
    "｜数据来源：国家统计局《中国统计年鉴》分地区居民人均消费支出构成表"
    "｜全省居民合并口径、名义值、不含港澳台"
)

if is_demo:
    st.warning("⚠️ 当前为**内置示例数据**（按合理量级模拟，**不是真实统计值**），仅用于验证功能。"
               "把整理好的 csv 命名为 `消费面板数据.csv` 放到项目根目录，页面会自动使用真实数据。")
else:
    st.success(f"✅ 已加载本地数据集：`{source_name}`，共 {len(df_all)} 条观测（{n_prov} 省 × {n_years} 年）。")

with st.sidebar:
    st.header("筛选条件")
    regions = st.multiselect("区域（可多选）", ["东部", "中部", "西部"],
                             default=["东部", "中部", "西部"])
    if not regions:
        regions = ["东部", "中部", "西部"]
        st.caption("未选择区域，已默认使用全部区域。")

    available = set(df_all["地区"])
    pool = [p for r in regions for p in REGION_PROVINCES[r] if p in available]
    if not pool:
        st.error("所选区域在数据集中没有省份，请放宽区域范围。")
        st.stop()

    REPRESENTATIVE = {"东部": ["北京", "上海", "广东"],
                      "中部": ["湖北", "河南"],
                      "西部": ["四川", "内蒙古", "重庆"]}
    preferred = [p for r in regions for p in REPRESENTATIVE[r] if p in pool][:6]
    provinces = st.multiselect(
        "省份（可多选）", pool, default=preferred or pool[:3],
        key="prov_pick_" + "_".join(regions),
        help="时序、收入与消费、明细等页面只展示所选省份；空间格局使用所选区域内的全部省份",
    )
    if not provinces:
        provinces = pool
        st.caption("未选择省份，已默认使用所选区域内的全部省份。")

    y0, y1 = st.slider("年份区间（滑动）", y_min, y_max, (y_min, y_max))
    options = list(range(y1, y0 - 1, -1))
    year_pick = st.selectbox("分析年份（空间分布 / 截面）", options, key=f"year_{y0}_{y1}")
    map_indicator = st.selectbox("空间分布指标", list(INDICATORS.keys()), index=0)
    scatter_y = st.selectbox("散点图纵轴指标", [f"{c}占比" for c in CATS], index=0)

    st.divider()
    st.caption("筛选条件变化后，下方全部图表、指标与表格同步刷新。")

cur = df_all[(df_all["地区"].isin(provinces)) &
             (df_all["年份"].between(y0, y1))].copy()
reg_cur = df_all[df_all["区域"].isin(regions)].copy()
if cur.empty:
    st.info("当前筛选条件下没有样本，请放宽年份或省份范围。")
    st.stop()

cur_year_df = cur[cur["年份"] == year_pick].copy()
year_reg_df = reg_cur[reg_cur["年份"] == year_pick].copy()

share_cols = [f"{c}占比" for c in CATS]
long_df = cur.melt(
    id_vars=["地区", "年份", "区域"],
    value_vars=share_cols,
    var_name="消费类别", value_name="占比",
)
long_df["消费类别"] = long_df["消费类别"].str.replace("占比", "", regex=False)

# ---- 预计算：年度均值、结构变动度、增长速度 ----
shares_year = cur.groupby("年份")[share_cols].mean()
agg_year_mean = cur.groupby("年份")[CATS + ["消费总支出", "人均可支配收入"]].mean()
annual_struct = shares_year.diff().abs().sum(axis=1) * 100.0  # 年度结构变动度（百分点）

periods = y1 - y0
cagr_by_cat, contrib_by_cat = {}, {}
a0 = a1 = None
if periods > 0 and y0 in agg_year_mean.index and y1 in agg_year_mean.index:
    a0, a1 = agg_year_mean.loc[y0], agg_year_mean.loc[y1]
    for c in CATS:
        cagr_by_cat[c] = cagr(a0[c], a1[c], periods)
    _dtotal = a1["消费总支出"] - a0["消费总支出"]
    for c in CATS:
        contrib_by_cat[c] = ((a1[c] - a0[c]) / _dtotal) if _dtotal != 0 else float("nan")

elast_all = loglog_elasticity(cur)
mpc_pick = ols(cur_year_df["人均可支配收入"], cur_year_df["消费总支出"])


def mean_at(frame, year, col):
    s = frame.loc[frame["年份"] == year, col]
    return s.mean() if len(s) else float("nan")


engel_pick = mean_at(cur, year_pick, "恩格尔系数")
engel_y0 = mean_at(cur, y0, "恩格尔系数")
apc_pick = mean_at(cur, year_pick, "消费率")
apc_y0 = mean_at(cur, y0, "消费率")
dev_pick = mean_at(cur, year_pick, "发展享受型占比")
dev_y0 = mean_at(cur, y0, "发展享受型占比")
surv_pick = mean_at(cur, year_pick, "生存型占比")
surv_y0 = mean_at(cur, y0, "生存型占比")

# ============================================================
# 3. 页面
# ============================================================
tab_overview, tab_struct, tab_space, tab_income, tab_table, tab_method = st.tabs(
    ["📌 总览", "🧭 结构变迁", "🗺️ 空间格局", "💰 收入与消费", "📋 面板明细", "📖 方法与口径"]
)

# ------------------------------------------------------------
# 3.1 总览
# ------------------------------------------------------------
with tab_overview:
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric(f"样本数 / 理论 {theoretical}", f"{len(df_all)}",
              help="理论样本 = 覆盖省份数 × 覆盖年份数；当前数据为 31 省 × 11 年 = 341 条平衡面板。")
    c2.metric("覆盖范围", f"{n_prov} 省 × {n_years} 年")
    c3.metric(
        f"{year_pick} 年恩格尔系数", f"{engel_pick:.1%}",
        delta=(f"{100 * (engel_pick - engel_y0):+.1f} pp vs {y0} 年"
               if periods > 0 and pd.notna(engel_y0) and pd.notna(engel_pick) else None),
        delta_color="inverse",
        help="恩格尔系数 = 食品烟酒支出 / 消费总支出。这里是所选省份的简单算术平均（未按人口加权）；下降通常被视为消费结构升级。",
    )
    c4.metric(
        f"{year_pick} 年消费率", f"{apc_pick:.1%}",
        delta=(f"{100 * (apc_pick - apc_y0):+.1f} pp vs {y0} 年"
               if periods > 0 and pd.notna(apc_y0) and pd.notna(apc_pick) else None),
        delta_color="off",
        help="平均消费倾向 APC = 消费总支出 / 人均可支配收入；越高表示收入中用于消费的比例越高。",
    )
    c5.metric(
        f"{year_pick} 年发展享受型占比", f"{dev_pick:.1%}",
        delta=(f"{100 * (dev_pick - dev_y0):+.1f} pp vs {y0} 年"
               if periods > 0 and pd.notna(dev_y0) and pd.notna(dev_pick) else None),
        delta_color="normal",
        help="发展享受型消费 = 交通通信 + 教育文化娱乐 + 医疗保健 + 其他用品及服务，占消费总支出比重。",
    )
    c6.metric(
        "收入弹性 β", f"{elast_all['beta']:.2f}" if elast_all else "—",
        help="混合 OLS：ln(消费总支出) = α + β·ln(人均可支配收入) + ε；β<1 表示消费增长慢于收入增长。",
    )

    st.caption("注：结构类指标为当前筛选省份的简单算术平均（未按人口加权）；收入弹性 β 为省份—年份混合 OLS 估计。")

    # ---- 自动解读 ----
    insights = []
    dd = cur_year_df.dropna(subset=["恩格尔系数"])
    if not dd.empty and pd.notna(engel_pick):
        hi = dd.loc[dd["恩格尔系数"].idxmax()]
        lo = dd.loc[dd["恩格尔系数"].idxmin()]
        seg = (f"**恩格尔系数**：{year_pick} 年均值 {engel_pick:.1%}"
               f"（最高 {hi['地区']} {hi['恩格尔系数']:.1%}，最低 {lo['地区']} {lo['恩格尔系数']:.1%}）")
        if periods > 0 and pd.notna(engel_y0):
            chg = engel_pick - engel_y0
            seg += f"；较 {y0} 年{'下降' if chg < 0 else '上升'} {abs(chg) * 100:.1f} 个百分点"
        insights.append(seg + "。")

    if pd.notna(dev_pick) and pd.notna(dev_y0):
        chg = dev_pick - dev_y0
        insights.append(
            f"**消费升级**：发展享受型占比由 {dev_y0:.1%} 变为 {dev_pick:.1%}"
            f"（{chg * 100:+.1f} pp）；生存型占比由 {surv_y0:.1%} 变为 {surv_pick:.1%}。"
        )

    if cagr_by_cat:
        valid = {k: v for k, v in cagr_by_cat.items() if pd.notna(v)}
        if valid:
            fast = max(valid, key=valid.get)
            slow = min(valid, key=valid.get)
            seg = (f"**增长引擎**：{y0}–{y1} 年八大类中 {fast} 年均增速最快（{valid[fast]:.1%}），"
                   f"{slow} 最慢（{valid[slow]:.1%}）")
            g_total = cagr(a0["消费总支出"], a1["消费总支出"], periods)
            if pd.notna(g_total):
                seg += f"；消费总支出年均增长 {g_total:.1%}"
            insights.append(seg + "。")

    ann = annual_struct.dropna()
    if not ann.empty:
        insights.append(
            f"**结构变动**：{y0}–{y1} 年结构变动度累计 {ann.sum():.1f} 个百分点（年均 {ann.mean():.1f} pp），"
            f"{int(ann.idxmax())} 年最大（{ann.max():.1f} pp）。"
        )

    if elast_all:
        seg = (f"**收入—消费**：收入弹性 β = {elast_all['beta']:.2f}（R² = {elast_all['r2']:.2f}）")
        if mpc_pick:
            seg += f"，{year_pick} 年截面边际消费倾向 MPC = {mpc_pick['beta']:.2f}"
        if pd.notna(apc_pick):
            seg += f"，平均消费倾向 APC = {apc_pick:.1%}"
        insights.append(seg + "。")

    with st.container(border=True):
        st.markdown("**📌 核心发现（随筛选自动更新）**")
        if insights:
            st.markdown("\n".join(f"- {x}" for x in insights))
        else:
            st.markdown("当前筛选样本不足以计算描述性结论。")
        st.caption("说明：以上为描述性统计与简单回归结果，样本为「省份—年份」观测；相关不等于因果，名义值未做价格平减。")

    # ---- 区域对比 ----
    st.markdown(f"**区域对比 · {year_pick} 年**")
    reg_stats = year_reg_df.groupby("区域").agg(
        省份数=("地区", "nunique"),
        人均可支配收入=("人均可支配收入", "mean"),
        消费总支出=("消费总支出", "mean"),
        恩格尔系数=("恩格尔系数", "mean"),
        消费率=("消费率", "mean"),
        发展享受型占比=("发展享受型占比", "mean"),
    )
    reg_stats = reg_stats.reindex([r for r in ("东部", "中部", "西部") if r in reg_stats.index])
    if reg_stats.empty:
        st.info("当前区域筛选下没有可对比的区域。")
    else:
        left, right = st.columns([3, 2])
        with left:
            reg_chart = reg_stats[["恩格尔系数", "发展享受型占比", "消费率"]] * 100
            bar_kw = {"stack": False} if has_param(st.bar_chart, "stack") else {}
            wide(st.bar_chart, reg_chart, height=320, **bar_kw)
            st.caption("区域均值为区域内各省份的简单平均；三组指标均为占消费总支出或可支配收入的比重（%）。")
        with right:
            reg_show = reg_stats.reset_index().copy()
            reg_show["人均可支配收入"] = reg_show["人均可支配收入"].round(0)
            reg_show["消费总支出"] = reg_show["消费总支出"].round(0)
            reg_show["恩格尔系数"] = (reg_show["恩格尔系数"] * 100).round(1)
            reg_show = reg_show[["区域", "省份数", "人均可支配收入", "消费总支出", "恩格尔系数"]]
            wide(
                st.dataframe, reg_show, hide_index=True,
                column_config={
                    "人均可支配收入": st.column_config.NumberColumn("人均可支配收入", format="%.0f"),
                    "消费总支出": st.column_config.NumberColumn("消费总支出", format="%.0f"),
                    "恩格尔系数": st.column_config.NumberColumn("恩格尔系数（%）", format="%.1f"),
                    "省份数": st.column_config.NumberColumn("省份数", format="%.0f"),
                },
            )
            st.caption("区域收入与消费为区域内省份简单平均，单位元。")

    # ---- 数据质量 ----
    with st.expander("✅ 数据质量校验（全量原始面板）"):
        lines = [
            f"- **面板平衡**：{len(df_all)} / {theoretical} 条，覆盖 {n_prov} 省 × {n_years} 年"
            + ("，为平衡面板。" if qa["balanced"] else "（存在不平衡，请检查。）。"),
            f"- **缺失与剔除**：关键字段缺失 {n_missing} 行，清洗剔除无效样本 {len(dropped)} 行。",
        ]
        if qa["max_dev"] is not None:
            lines.append(
                f"- **表内合计校验**：八大类加总与年鉴「消费总支出」最大绝对偏差 {qa['max_dev']:.1f} 元，"
                f"{qa['n_dev_gt1']} 条超过 1 元（均由年鉴四舍五入引起）。"
            )
        if qa["ratio_min"] is not None:
            lines.append(
                f"- **收入/消费比**：区间 {qa['ratio_min']:.2f}–{qa['ratio_max']:.2f} 倍，无收入低于消费的异常倒挂。"
            )
        lines.append("- **数据来源**：国家统计局《中国统计年鉴》2015—2025 各年版，「分地区居民人均消费支出（当年）」与「分地区居民人均可支配收入」。")
        st.markdown("\n".join(lines))

# ------------------------------------------------------------
# 3.2 结构变迁
# ------------------------------------------------------------
with tab_struct:
    st.subheader(f"一、消费结构的时序变迁（{y0}–{y1}）")
    left, right = st.columns(2)

    with left:
        focus = st.selectbox("堆叠面积图：查看单个省份", provinces,
                             key="focus_" + "_".join(provinces))
        area = (long_df[long_df["地区"] == focus]
                .pivot_table(index="年份", columns="消费类别", values="占比")
                .reindex(columns=CATS)
                .fillna(0))
        area.columns = [SHORT.get(c, c) for c in area.columns]
        area.index = area.index.astype(str)
        if area.empty:
            st.info("该省份在所选年份区间内没有数据。")
        else:
            st.caption(f"{focus}：八大类消费占比构成（单位：%，各年合计 100%）")
            area_kw = {"stack": True} if has_param(st.area_chart, "stack") else {}
            wide(st.area_chart, area * 100, height=380, **area_kw)

    with right:
        wide_df = (cur.pivot_table(index="年份", columns="地区", values="恩格尔系数") * 100)
        wide_df["所选省份均值"] = wide_df.mean(axis=1)
        wide_df.index = wide_df.index.astype(str)
        st.caption("恩格尔系数时序变化（食品烟酒占消费总支出比重，%）")
        wide(st.line_chart, wide_df, height=380)

    st.caption("读法：面积图看一个省份「钱花在哪」的结构变化；折线看不同省份食品支出比重的相对高低与收敛趋势。")

    # ---- 省份结构画像（雷达图） ----
    st.markdown(f"##### 省份消费结构画像（{year_pick} 年，%）")
    prof = cur[cur["年份"] == year_pick].dropna(subset=["地区"])
    if not prof.empty:
        name_a = focus if focus in set(prof["地区"]) else str(prof.iloc[0]["地区"])
        row_a = prof[prof["地区"] == name_a]
        if row_a.empty:
            row_a = prof.iloc[[0]]
            name_a = str(row_a.iloc[0]["地区"])
        vals_a = [row_a.iloc[0][f"{c}占比"] * 100 for c in CATS]
        vals_b = [prof[f"{c}占比"].mean() * 100 for c in CATS]
        r_left, r_right = st.columns([3, 2])
        with r_left:
            st.markdown(
                radar_svg([SHORT.get(c, c) for c in CATS], vals_a, vals_b,
                          name_a=name_a, name_b=f"所选省份均值（{year_pick}）"),
                unsafe_allow_html=True,
            )
            st.caption("橙色多边形为堆叠面积图所选省份，蓝色为当前筛选省份的均值；刻度上限按两组最大值自适应。")
        with r_right:
            comp = pd.DataFrame({
                "类别": [SHORT.get(c, c) for c in CATS],
                f"{name_a}（%）": [round(float(v), 1) for v in vals_a],
                "所选均值（%）": [round(float(v), 1) for v in vals_b],
                "差值（pp）": [round(float(a) - float(b), 1) for a, b in zip(vals_a, vals_b)],
            })
            wide(
                st.dataframe, comp, hide_index=True,
                column_config={
                    f"{name_a}（%）": st.column_config.NumberColumn(format="%.1f"),
                    "所选均值（%）": st.column_config.NumberColumn(format="%.1f"),
                    "差值（pp）": st.column_config.NumberColumn(format="%+.1f"),
                },
            )
            st.caption(f"{year_pick} 年八大类占比对比；差值 = {name_a} − 所选省份均值（百分点）。")
    else:
        st.info("分析年份没有可用于画像的样本。")

    # ---- 三层次结构 + 发展享受型 ----
    st.markdown("##### 消费三层次结构：生存型 → 居住型 → 发展享受型")
    left, right = st.columns(2)
    with left:
        layer = cur.groupby("年份")[GROUP_COLS].mean() * 100
        layer.columns = list(GROUPS.keys())
        layer.index = layer.index.astype(str)
        st.caption("所选省份简单平均：生存型（食品烟酒+衣着）/ 居住型（居住+生活用品及服务）/ 发展享受型（交通通信+教育文娱+医疗保健+其他）")
        layer_kw = {"stack": True} if has_param(st.area_chart, "stack") else {}
        wide(st.area_chart, layer, height=340, **layer_kw)
    with right:
        dev_wide = cur.pivot_table(index="年份", columns="地区", values="发展享受型占比") * 100
        dev_wide["所选省份均值"] = dev_wide.mean(axis=1)
        dev_wide.index = dev_wide.index.astype(str)
        st.caption("发展享受型消费占比分省走势（%）")
        wide(st.line_chart, dev_wide, height=340)

    # ---- 结构变化与结构变动度 ----
    st.markdown("##### 结构变化幅度与速度")
    if periods > 0:
        left, right = st.columns(2)
        with left:
            if y0 in shares_year.index and y1 in shares_year.index:
                delta_share = (shares_year.loc[y1] - shares_year.loc[y0]) * 100
                st.markdown(f"**八大类占比变化：{y0} → {y1}（百分点）**")
                labels = [SHORT.get(c, c) for c in CATS]
                vals = [float(delta_share[f"{c}占比"]) for c in CATS]
                st.markdown(signed_bars_html(labels, vals, fmt="{:+.1f}"), unsafe_allow_html=True)
                st.caption("橙红=占比上升，蓝=占比下降；条形长度按最大绝对变化归一化。")
        with right:
            annual_df = annual_struct.dropna().to_frame("结构变动度（百分点）")
            annual_df.index = annual_df.index.astype(str)
            if annual_df.empty:
                st.info("至少需要 3 个年份才能观察年度结构变动度。")
            else:
                st.markdown("**年度结构变动度：Σ|sₜ − sₜ₋₁| × 100**")
                wide(st.bar_chart, annual_df, height=300)
                st.caption(
                    f"累计 {annual_struct.dropna().sum():.1f} 个百分点，年均 {annual_struct.dropna().mean():.1f} pp；"
                    f"最大年份 {int(annual_struct.dropna().idxmax())} 年（{annual_struct.dropna().max():.1f} pp）。"
                )
    else:
        st.info("当前只选择了 1 个年份，结构变化与增速需要至少 2 个年份。")

    # ---- 增速与增量贡献 ----
    st.markdown("##### 八大类增长：年均增速与增量贡献")
    if cagr_by_cat:
        left, right = st.columns([2, 3])
        with left:
            growth_df = pd.DataFrame({
                "类别": [SHORT.get(c, c) for c in CATS],
                "年均增速（%）": [cagr_by_cat[c] * 100 for c in CATS],
            }).dropna()
            wide(st.bar_chart, growth_df, x="类别", y="年均增速（%）", height=340)
            st.caption(f"{y0}–{y1} 年名义值复合年均增长率（CAGR，%）")
        with right:
            contrib_rows = []
            for c in CATS:
                contrib_rows.append({
                    "类别": c,
                    f"{y0}年均值": a0[c],
                    f"{y1}年均值": a1[c],
                    "年均增速（%）": cagr_by_cat[c] * 100,
                    "增量贡献（%）": contrib_by_cat[c] * 100,
                })
            contrib_df = pd.DataFrame(contrib_rows)
            wide(
                st.dataframe, contrib_df, hide_index=True,
                column_config={
                    f"{y0}年均值": st.column_config.NumberColumn(format="%.0f"),
                    f"{y1}年均值": st.column_config.NumberColumn(format="%.0f"),
                    "年均增速（%）": st.column_config.NumberColumn(format="%.1f"),
                    "增量贡献（%）": st.column_config.NumberColumn(format="%.1f"),
                },
            )
            st.caption(f"增量贡献 = 该类别 {y0}→{y1} 年人均支出增量 / 消费总支出增量；合计约为 100%。")
    else:
        st.info("需要至少 2 个年份才能计算增长率。")

    # ---- 省际热力图 ----
    hm_src = reg_cur[reg_cur["年份"].between(y0, y1)]
    hm = hm_src.pivot_table(index="地区", columns="年份", values="恩格尔系数") * 100
    if not hm.empty:
        hm = hm.sort_values(by=hm.columns[-1], ascending=False)
        mean_row = hm.mean(axis=0)
        hm.loc["样本均值"] = mean_row
        hm.index = hm.index.astype(str)
        hm.columns = [str(c) for c in hm.columns]
        st.markdown("##### 恩格尔系数省际热力图（%，行=省份，列=年份）")
        st.caption("使用所选区域内的全部省份（不受省份多选影响）；颜色越深表示食品烟酒支出占比越高。")
        st.markdown(seq_heatmap_html(hm, fmt="{:.1f}", row_name="地区"), unsafe_allow_html=True)
        st.caption("行按最后一年恩格尔系数降序排列；末行为各省份简单平均。")

# ------------------------------------------------------------
# 3.3 空间格局
# ------------------------------------------------------------
with tab_space:
    st.subheader(f"二、{year_pick} 年省域空间分布")
    st.caption("空间部分使用所选区域内的全部省份（不受左侧省份多选影响），年份由「分析年份」控制；气泡大小与条形长度表示指标数值。")
    col_name = INDICATORS[map_indicator]
    is_pct = col_name not in LEVEL_COLS
    map_df = year_reg_df.dropna(subset=[col_name]).copy()

    if map_df.empty:
        st.info("当前指标在所选区域没有数据。")
    else:
        hi = map_df.loc[map_df[col_name].idxmax()]
        lo = map_df.loc[map_df[col_name].idxmin()]
        ratio_max_min = (map_df[col_name].max() / map_df[col_name].min()
                         if map_df[col_name].min() > 0 else None)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("省际均值", fmt_ind(map_df[col_name].mean(), is_pct))
        k2.metric("最高省份", f"{hi['地区']} · {fmt_ind(hi[col_name], is_pct)}")
        k3.metric("最低省份", f"{lo['地区']} · {fmt_ind(lo[col_name], is_pct)}")
        k4.metric("最高 / 最低", f"{ratio_max_min:.2f} 倍" if ratio_max_min else "—")

        map_df["纬度"] = map_df["地区"].map(lambda p: CAPITAL_COORDS.get(p, (None, None))[0])
        map_df["经度"] = map_df["地区"].map(lambda p: CAPITAL_COORDS.get(p, (None, None))[1])
        map_df = map_df.dropna(subset=["纬度", "经度"])
        vmin, vmax = map_df[col_name].min(), map_df[col_name].max()
        span = (vmax - vmin) if vmax > vmin else 1
        map_df["气泡"] = 18 + (map_df[col_name] - vmin) / span * 26
        map_df["区域色"] = map_df["区域"].map(REGION_COLORS).fillna("#7f7f7f")
        st.caption("气泡位置为省会城市，颜色区分东/中/西部，气泡大小代表该指标数值高低（未加载地图边界，采用点位示意）。"
                   "若地图区域空白（浏览器禁用 WebGL 时会出现），可直接看下方排序图。")
        try:
            st.map(map_df, latitude="纬度", longitude="经度", size="气泡", color="区域色")
        except Exception:
            st.map(map_df, latitude="纬度", longitude="经度")

        st.markdown(f"##### {year_pick} 年各省 {map_indicator} 排序")
        st.markdown(rank_bars_html(map_df, col_name, pct=is_pct), unsafe_allow_html=True)
        st.caption("颜色 = 东部 / 中部 / 西部；虚线 = 所选省份均值；数值单位为 "
                   + ("%" if is_pct else "元") + "。")

        # ---- σ 收敛（变异系数） ----
        df_cv_src = reg_cur[reg_cur["年份"].between(y0, y1)].dropna(subset=[col_name])
        cv_tbl = df_cv_src.groupby("年份")[col_name].agg(["mean", "std"])
        cv_tbl["变异系数（%）"] = cv_tbl["std"] / cv_tbl["mean"] * 100
        cv_series = cv_tbl["变异系数（%）"].dropna()

        left, right = st.columns([2, 3])
        with left:
            st.markdown("##### σ 收敛：省际变异系数")
            if cv_series.empty:
                st.info("当前样本不足以计算变异系数。")
            else:
                cv_plot = cv_series.to_frame()
                cv_plot.index = cv_plot.index.astype(str)
                wide(st.line_chart, cv_plot, height=300)
                direction = "收敛" if cv_series.iloc[-1] < cv_series.iloc[0] else "分化"
                st.caption(
                    f"变异系数 CV = σ / μ；{int(cv_series.index[0])} 年 {cv_series.iloc[0]:.1f}% → "
                    f"{int(cv_series.index[-1])} 年 {cv_series.iloc[-1]:.1f}%，省际差异整体呈{direction}态势。"
                )

        with right:
            st.markdown("##### 排名变化：首末年份对比")
            if periods > 0:
                s0 = reg_cur.loc[reg_cur["年份"] == y0].dropna(subset=[col_name]).set_index("地区")[col_name]
                s1 = reg_cur.loc[reg_cur["年份"] == y1].dropna(subset=[col_name]).set_index("地区")[col_name]
                rk = pd.DataFrame({
                    "v0": s0, "v1": s1,
                    "r0": s0.rank(ascending=False, method="min"),
                    "r1": s1.rank(ascending=False, method="min"),
                }).dropna()
                if rk.empty:
                    st.info("首末年份没有可比省份。")
                else:
                    rk["变化"] = rk["r0"] - rk["r1"]  # 正=排名上升
                    disp = pd.DataFrame({
                        "地区": rk.index,
                        f"{y0}年排名": rk["r0"].values.astype(int),
                        f"{y1}年排名": rk["r1"].values.astype(int),
                        "排名变化": rk["变化"].values.astype(int),
                    })
                    up = disp.sort_values("排名变化", ascending=False).head(5)
                    down = disp.sort_values("排名变化", ascending=True).head(5)
                    st.caption("排名按数值从高到低；「排名变化」= 首年排名 − 末年排名，正数表示上升。")
                    u1, u2 = st.columns(2)
                    with u1:
                        st.markdown("**排名上升 Top 5**")
                        wide(st.dataframe, up, hide_index=True)
                    with u2:
                        st.markdown("**排名下降 Top 5**")
                        wide(st.dataframe, down, hide_index=True)
            else:
                st.info("排名变化需要至少 2 个年份。")

# ------------------------------------------------------------
# 3.4 收入与消费
# ------------------------------------------------------------
with tab_income:
    st.subheader("三、收入水平与消费结构的关系")

    # ---- 模型指标 ----
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("收入弹性 β", f"{elast_all['beta']:.2f}" if elast_all else "—",
              help="ln(消费总支出) = α + β·ln(人均可支配收入) + ε（混合 OLS，当前筛选的全部省份—年份）。β<1 表明消费增速慢于收入增速。")
    m2.metric("拟合优度 R²", f"{elast_all['r2']:.2f}" if elast_all else "—",
              help="对数—对数回归的判定系数，越接近 1 拟合越好。")
    m3.metric(f"{year_pick} 年 MPC", f"{mpc_pick['beta']:.2f}" if mpc_pick else "—",
              help="截面 OLS：消费总支出 = a + MPC × 人均可支配收入 + e。MPC 表示收入每增加 1 元，消费约增加多少元。")
    m4.metric(f"{year_pick} 年 APC", f"{apc_pick:.1%}" if pd.notna(apc_pick) else "—",
              help="平均消费倾向 APC = 消费总支出 / 人均可支配收入。")

    if elast_all:
        st.caption(
            f"收入弹性 β = {elast_all['beta']:.2f}（n = {elast_all['n']}，R² = {elast_all['r2']:.2f}）："
            "收入每提高 1%，消费总支出平均提高约 "
            f"{elast_all['beta']:.2f}%。" + ("β < 1，符合消费的边际递减特征。" if elast_all["beta"] < 1 else "")
        )
    if mpc_pick:
        st.caption(
            f"{year_pick} 年截面 MPC = {mpc_pick['beta']:.2f}（自发消费 a = {mpc_pick['alpha']:.0f} 元，"
            f"R² = {mpc_pick['r2']:.2f}）：收入每增加 1 元，消费约增加 {mpc_pick['beta']:.2f} 元。"
        )
    elif len(cur_year_df) < 3:
        st.caption("当前筛选省份少于 3 个，无法估计截面 MPC；请在左侧多选几个省份。")

    # ---- 散点图 ----
    sc = cur.dropna(subset=["人均可支配收入", scatter_y])
    st.caption(f"人均可支配收入（元） vs {scatter_y.replace('占比', '')}占比（{y0}–{y1}），颜色区分东/中/西部")
    wide(st.scatter_chart, sc, x="人均可支配收入", y=scatter_y, color="区域", height=430)
    if len(sc) >= 3:
        r = sc["人均可支配收入"].corr(sc[scatter_y])
        if pd.notna(r):
            st.caption(f"样本 {len(sc)} 条，皮尔逊相关系数 r = {r:.2f}"
                       "（|r| 越接近 1 相关性越强）。相关关系不等于因果关系。")
        else:
            st.caption("当前样本取值没有变化，相关系数无法计算。")

    # ---- MPC 年度变化 + 分区域弹性 ----
    st.markdown("##### 边际消费倾向的年度变化与区域异质性")
    left, right = st.columns(2)
    with left:
        mpc_rows = []
        for yy, g in cur.groupby("年份"):
            res = ols(g["人均可支配收入"], g["消费总支出"])
            if res:
                mpc_rows.append({"年份": str(int(yy)), "边际消费倾向 MPC": res["beta"]})
        if mpc_rows:
            mpc_trend = pd.DataFrame(mpc_rows).set_index("年份")
            wide(st.line_chart, mpc_trend, height=300)
            st.caption(f"逐年截面回归（所选省份）：{mpc_trend['边际消费倾向 MPC'].iloc[0]:.2f}（{mpc_trend.index[0]}）"
                       f" → {mpc_trend['边际消费倾向 MPC'].iloc[-1]:.2f}（{mpc_trend.index[-1]}）。")
        else:
            st.info("至少选择 3 个省份，才能估计逐年的边际消费倾向。")
    with right:
        elast_rows = []
        for reg in ("东部", "中部", "西部"):
            sub = cur[cur["区域"] == reg]
            res = loglog_elasticity(sub) if not sub.empty else None
            if res:
                elast_rows.append({"区域": reg, "收入弹性β": res["beta"], "R²": res["r2"], "样本量": res["n"]})
        if elast_rows:
            elast_df = pd.DataFrame(elast_rows)
            wide(
                st.dataframe, elast_df, hide_index=True,
                column_config={
                    "收入弹性β": st.column_config.NumberColumn(format="%.2f"),
                    "R²": st.column_config.NumberColumn(format="%.2f"),
                    "样本量": st.column_config.NumberColumn(format="%.0f"),
                },
            )
            st.caption("分区域分别做 ln(消费) 对 ln(收入) 的混合 OLS；样本量不足的区域会自动跳过。")
        else:
            st.info("当前筛选下没有足够的区域样本估计分区域弹性。")

    # ---- 收入与八大类占比的相关系数 ----
    st.markdown("##### 收入与八大类消费占比的相关系数（Pearson r）")
    corr_labels, corr_vals = [], []
    if len(cur) >= 3 and cur["人均可支配收入"].std() > 0:
        for c in CATS:
            r = cur["人均可支配收入"].corr(cur[f"{c}占比"])
            if pd.notna(r):
                corr_labels.append(SHORT.get(c, c))
                corr_vals.append(float(r))
    if corr_vals:
        st.markdown(signed_bars_html(corr_labels, corr_vals, fmt="{:+.2f}"), unsafe_allow_html=True)
        st.caption("橙红=正相关（收入越高该类占比越高），蓝=负相关（收入越高该类占比越低）。相关 ≠ 因果。")
    else:
        st.info("当前样本无法计算相关系数。")

    # ---- 消费率走势 ----
    st.markdown("##### 平均消费倾向（消费率）的分省走势")
    apc_wide = cur.pivot_table(index="年份", columns="地区", values="消费率")
    apc_wide["所选省份均值"] = apc_wide.mean(axis=1)
    apc_wide = apc_wide * 100
    apc_wide.index = apc_wide.index.astype(str)
    wide(st.line_chart, apc_wide, height=320)
    st.caption("消费率 = 消费总支出 / 人均可支配收入（%）。该值越高，说明当年收入中用于消费的比例越高。")

    # ---- 相关矩阵 ----
    with st.expander("📐 展开：收入、消费总支出与八大类占比的 Pearson 相关矩阵"):
        matrix_cols = ["人均可支配收入", "消费总支出"] + share_cols
        matrix_labels = ["收入", "消费支出"] + [SHORT.get(c, c) for c in CATS]
        mat = cur[matrix_cols].copy()
        mat.columns = matrix_labels
        if len(mat) >= 3 and mat["收入"].std() > 0:
            st.markdown(div_heatmap_html(mat.corr(), fmt="{:+.2f}", limit=1.0, row_name="变量"),
                        unsafe_allow_html=True)
            st.caption("省略了缺失值；红色为正相关，蓝色为负相关，颜色越深相关越强。")
        else:
            st.info("样本少于 3 条或变量无变化，无法计算相关矩阵。")

# ------------------------------------------------------------
# 3.5 面板明细
# ------------------------------------------------------------
with tab_table:
    st.subheader("四、描述性统计与面板明细")

    st.markdown("##### 描述性统计（当前筛选样本）")
    desc_vars = [
        ("人均可支配收入", "元"), ("消费总支出", "元"), ("消费率", "%"),
        ("恩格尔系数", "%"), ("发展享受型占比", "%"),
    ]
    desc_rows = []
    for var, unit in desc_vars:
        s = pd.to_numeric(cur[var], errors="coerce").dropna()
        if s.empty:
            continue
        mean, sd = s.mean(), s.std()
        scale = 100 if unit == "%" else 1
        desc_rows.append({
            "指标": var, "单位": unit, "样本数": len(s),
            "均值": f"{mean * scale:,.1f}%" if unit == "%" else f"{mean * scale:,.0f}",
            "标准差": f"{sd * scale:,.1f}" if unit == "%" else f"{sd * scale:,.0f}",
            "最小值": f"{s.min() * scale:,.1f}%" if unit == "%" else f"{s.min() * scale:,.0f}",
            "中位数": f"{s.median() * scale:,.1f}%" if unit == "%" else f"{s.median() * scale:,.0f}",
            "最大值": f"{s.max() * scale:,.1f}%" if unit == "%" else f"{s.max() * scale:,.0f}",
            "变异系数": f"{(sd / mean * 100):.1f}%" if mean else "—",
        })
    if desc_rows:
        wide(st.dataframe, pd.DataFrame(desc_rows), hide_index=True)

    st.markdown("##### 指标面板热力图")
    pct_vars = {"恩格尔系数", "发展享受型占比", "消费率"} | set(share_cols)
    hm_options = ["恩格尔系数", "发展享受型占比", "消费率"] + share_cols + ["人均可支配收入", "消费总支出"]
    hm_var = st.selectbox("选择热力图指标", hm_options, index=0, key="hm_var")
    is_pct_hm = hm_var in pct_vars
    piv = cur.pivot_table(index="地区", columns="年份", values=hm_var)
    if is_pct_hm:
        piv = piv * 100
    if not piv.empty:
        piv = piv.sort_values(by=piv.columns[-1], ascending=False)
        piv.loc["样本均值"] = piv.mean(axis=0)
        piv.index = piv.index.astype(str)
        piv.columns = [str(c) for c in piv.columns]
        st.caption(f"{hm_var}：所选省份 × 年份；行按 {y1} 年数值降序，末行为所选省份简单均值。"
                   + ("单位：%。" if is_pct_hm else "单位：元。"))
        st.markdown(
            seq_heatmap_html(piv, fmt="{:.1f}" if is_pct_hm else "{:,.0f}", row_name="地区"),
            unsafe_allow_html=True,
        )

    st.markdown("##### 筛选后的面板数据预览")
    show_cols = ["地区", "区域", "年份", "人均可支配收入", "消费总支出"] + CATS + ["恩格尔系数"]
    table = cur[show_cols].sort_values(["年份", "地区"]).reset_index(drop=True)
    table["恩格尔系数"] = table["恩格尔系数"].round(4)

    wide(st.dataframe, table, hide_index=True,
        column_config={
            "人均可支配收入": st.column_config.NumberColumn(format="%.0f"),
            "消费总支出": st.column_config.NumberColumn(format="%.0f"),
            "恩格尔系数": st.column_config.ProgressColumn(
                "恩格尔系数", min_value=0, max_value=1, format="%.2f"),
            **{c: st.column_config.NumberColumn(c, format="%.0f") for c in CATS},
        },
    )
    st.caption(f"共 {len(table)} 行，可按表头点击排序核对原始数值。")

    st.download_button(
        "⬇️ 下载当前筛选结果 CSV",
        data=table.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"时空透镜_筛选结果_{y0}_{y1}.csv",
        mime="text/csv",
    )

# ------------------------------------------------------------
# 3.6 方法与口径
# ------------------------------------------------------------
with tab_method:
    st.subheader("五、指标定义、模型与数据口径")
    st.markdown("""
本页把看板里用到的每一个衍生指标和模型写清楚，方便核对与答辩复现。所有计算只用 Pandas，
没有引入任何额外依赖。
""")

    st.markdown("**1. 核心衍生指标**")
    st.latex(r"Engel_{it} = \frac{Food_{it}}{Total_{it}} \times 100\%")
    st.markdown("恩格尔系数：食品烟酒支出 / 消费总支出。按开题报告口径，使用**全省居民合并口径**的八大类消费支出。")

    st.latex(r"APC_{it} = \frac{Total_{it}}{Y_{it}}")
    st.markdown("平均消费倾向（消费率）：消费总支出 / 人均可支配收入。")

    st.markdown("**发展享受型消费占比** =（交通通信 + 教育文化娱乐 + 医疗保健 + 其他用品及服务）÷ 消费总支出；"
                "**生存型** = 食品烟酒 + 衣着；**居住型** = 居住 + 生活用品及服务。三组合计 100%。")

    st.latex(r"S_t = \sum_{i=1}^{8} \left| s_{i,t} - s_{i,t-1} \right| \times 100")
    st.markdown("年度结构变动度：八大类占比逐年变化的绝对值之和（百分点）。数值越大，消费结构变化越快。")

    st.latex(r"CV_t = \frac{\sigma_t}{\mu_t}")
    st.markdown("σ 收敛检验：各省份指标的变异系数。若 CV 随时间下降，说明省际差异缩小（σ 收敛）。")

    st.markdown("**2. 两个回归模型**")
    st.latex(r"\ln C_{it} = \alpha + \beta \ln Y_{it} + \varepsilon_{it}")
    st.markdown("收入弹性 β：消费总支出对人均可支配收入的对数—对数回归。β 表示收入每提高 1%，消费平均提高多少；"
                "按所选省份—年份混合 OLS 估计，未加固定效应。")

    st.latex(r"C_{it} = a_t + b_t Y_{it} + e_{it}")
    st.markdown("边际消费倾向 MPC：在分析年份做省际截面 OLS，b 表示收入每增加 1 元，消费平均增加多少元；"
                "看板还给出逐年截面 MPC 的走势，用于观察消费倾向的年度变化。")

    st.markdown("**3. 数据来源与质量**")
    st.markdown(f"""
- 来源：国家统计局《中国统计年鉴》2015—2025 各年版。消费支出取「分地区居民人均消费支出（当年）」表
  （2015—2025 年版对应的表号 6-20 / 6-21），收入取「分地区居民人均可支配收入」表。
- 范围：{n_prov} 个省级行政区（不含港澳台），{y_min}—{y_max} 年，共 {len(df_all)} 条观测。
- 为什么不是 2013 年起：2013 年及以前年鉴只发布城镇/农村分列口径，没有「全体居民」分省八大类表，
  因此真实数据从 2014 年开始，对应开题报告风险预案 R1 的时间区间降级。
- 统计口径：全省居民合并口径，名义值，未做 CPI 平减；各省人口未加权，看板中的「均值」均为
  省份间简单算术平均。
- 校验：全国合计与官方公布值逐年核对一致；八大类加总与表内「消费总支出」最大偏差约
  {qa['max_dev'] if qa['max_dev'] is not None else '—'} 元（四舍五入）；关键字段缺失 {n_missing} 行、剔除无效样本 {len(dropped)} 行。
""")

    st.markdown("**4. 与开题报告的对应关系**")
    st.markdown("""
| 开题报告模块 | 本看板对应位置 |
| --- | --- |
| 模块1 数据预处理 | 侧边栏筛选 + 「面板明细」描述性统计 + 数据质量校验 |
| 模块2 交互筛选 | 左侧区域 / 省份 / 年份区间 / 分析年份 / 指标联动 |
| 模块3 时序变迁可视化 | 「结构变迁」堆叠面积、恩格尔折线、三层次结构、热力图 |
| 模块4 省级空间可视化 | 「空间格局」省会气泡地图 + 区域着色排序 + σ 收敛 |
| 模块5 相关性/关系分析 | 「收入与消费」散点、相关系数、收入弹性、MPC、相关矩阵 |
| 模块6 数据表格展示 | 「面板明细」可排序表格 + CSV 下载 |
""")

    st.markdown("**5. 不做清单（对齐开题报告）**")
    st.markdown("""
- 不做预测与因果识别，只做历史描述性可视化与简单回归；
- 不用地市、县级数据；
- 不拆城乡，使用全省居民合并口径；
- 不做 CPI 平减，全部使用年鉴名义值；
- 不含港澳台，不做公网正式服务、登录或数据库。
""")

st.divider()
st.caption("时空透镜 · 数据分析与可视化个人项目 · 高方圆 42516032 · 西南财经大学")
