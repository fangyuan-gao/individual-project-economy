import streamlit as st

st.title("时空透镜：中国省域居民消费结构演化解析")
st.write("这是我在数据分析课上部署的第一个 Streamlit 云端应用。")

技术栈：Python + Pandas（数据清洗）+ Plotly（交互绘图）+ Streamlit（看板）
"""

import json
import os

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ============================================================
# 0. 基础配置：八大类消费、东中西三大区域
# ============================================================
st.set_page_config(page_title="时空透镜", page_icon="🔍", layout="wide")

CATS = ["食品烟酒", "衣着", "居住", "生活用品及服务",
        "交通通信", "教育文化娱乐", "医疗保健", "其他用品及服务"]

REGION_PROVINCES = {
    "东部": ["北京", "天津", "河北", "辽宁", "上海", "江苏", "浙江",
             "福建", "山东", "广东", "海南"],
    "中部": ["山西", "吉林", "黑龙江", "安徽", "江西", "河南", "湖北", "湖南"],
    "西部": ["内蒙古", "广西", "重庆", "四川", "贵州", "云南", "西藏",
             "陕西", "甘肃", "青海", "宁夏", "新疆"],
}
PROVINCE_REGION = {p: r for r, ps in REGION_PROVINCES.items() for p in ps}
ALL_PROVINCES = list(PROVINCE_REGION.keys())

YEAR_START, YEAR_END = 2013, 2024

# 指标名 -> 列名（占比列）
INDICATORS = {
    "恩格尔系数（食品烟酒占比）": "恩格尔系数",
    "居住消费占比": "居住占比",
    "教育文化娱乐占比": "教育文化娱乐占比",
    "交通通信占比": "交通通信占比",
    "医疗保健占比": "医疗保健占比",
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_CANDIDATES = [
    os.path.join(BASE_DIR, "data", "消费面板数据.csv"),
    os.path.join(BASE_DIR, "data", "全国31省居民消费面板数据.csv"),
    os.path.join(BASE_DIR, "消费面板数据.csv"),
]

COLOR_SEQ = px.colors.qualitative.Set2


# ============================================================
# 1. 模块1：数据预处理
# ============================================================

def _base_income() -> dict:
    """各省 2013 年居民人均可支配收入量级（单位：元），用于示例数据的基础值"""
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
    """
    生成内置示例数据（31省 × 2013-2024）。
    注意：这是按合理量级模拟出来的演示数据，不是真实统计值，
    仅用于在没有 csv 时把六个模块跑通；接入年鉴数据后不会被使用。
    """
    rng = np.random.default_rng(20261202)
    base = _base_income()
    rows = []

    for prov, income0 in base.items():
        tier = income0 / 42000  # 收入水平代理：0~1
        for t, year in enumerate(range(YEAR_START, YEAR_END + 1)):
            income = income0 * (1.062 ** t) * (1 + rng.normal(0, 0.012))

            # 先给出八类消费的“权重”，再归一化成占比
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
            w = {k: max(v, 0.01) * (1 + rng.normal(0, 0.01)) for k, v in w.items()}
            s = sum(w.values())
            shares = {k: v / s for k, v in w.items()}

            # 消费倾向随收入水平与年份小幅上升
            total = income * (0.62 + 0.03 * tier + 0.0018 * t)

            row = {"地区": prov, "年份": year, "人均可支配收入": round(income, 0)}
            for k in CATS:
                row[k] = round(shares[k] * total, 0)
            rows.append(row)

    return pd.DataFrame(rows)


def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """把年鉴里五花八门的列名（如“食品烟酒支出”“居住(元)”）统一成标准列名"""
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
        base = (c.replace("支出", "")
                 .replace("（元）", "").replace("(元)", "")
                 .replace(" ", "").strip())
        if base in CATS:
            rename[col] = base
    return df.rename(columns=rename)


@st.cache_data(show_spinner=False)
def load_raw():
    """读取 csv；找不到就用内置示例数据。返回 (原始表, 是否示例数据, 数据来源说明)"""
    for path in DATA_CANDIDATES:
        if os.path.exists(path):
            df = pd.read_csv(path)
            return _standardize_columns(df), False, os.path.relpath(path, BASE_DIR)
    return build_demo_data(), True, "内置示例数据（模拟生成，非真实统计值）"


@st.cache_data(show_spinner=False)
def prepare(df: pd.DataFrame):
    """
    清洗 + 衍生字段：
      总支出 = 八大类之和
      各类占比 = 该类支出 / 总支出
      恩格尔系数 = 食品烟酒占比
    缺失处理：支出合计为 0 或关键字段为空的样本直接剔除，并统计条数。
    """
    df = df.copy()
    df["地区"] = df["地区"].astype(str).str.strip()
    df["年份"] = pd.to_numeric(df["年份"], errors="coerce")
    num_cols = ["人均可支配收入"] + CATS
    for c in num_cols:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")

    total_missing = int(df[num_cols].isna().any(axis=1).sum())

    df["消费总支出"] = df[CATS].sum(axis=1, min_count=len(CATS))
    # 支出合计为 0 / 缺失的判断
    bad = df["消费总支出"].isna() | (df["消费总支出"] <= 0) | df["年份"].isna()
    dropped = df[bad].copy()
    df = df[~bad].copy()

    df["年份"] = df["年份"].astype(int)
    df["区域"] = df["地区"].map(PROVINCE_REGION).fillna("其他")

    for c in CATS:
        df[f"{c}占比"] = df[c] / df["消费总支出"]
    df["恩格尔系数"] = df["食品烟酒占比"]

    return df.reset_index(drop=True), dropped, total_missing


# ============================================================
# 2. 模块2：交互筛选控件（侧边栏）
# ============================================================

st.title("🔍 时空透镜：中国省域居民消费结构演化解析")
st.caption("2013–2024 年 31 省（自治区、直辖市）居民八大类消费面板数据的交互式可视化"
           "｜全省居民合并口径、名义值、不含港澳台")

raw, is_demo, source_name = load_raw()
df_all, dropped, n_missing = prepare(raw)

if df_all.empty:
    st.error("没有读到可用数据。请检查 csv 的列名是否包含：地区、年份、人均可支配收入、八大类消费支出。")
    st.stop()

if is_demo:
    st.warning(
        "⚠️ 当前展示的是**内置示例数据**（按合理量级模拟生成，**不是真实统计值**），"
        "只用于验证看板六项功能是否正常。把《中国统计年鉴》整理好的 csv 放到 "
        "`data/消费面板数据.csv` 后，页面会自动切换为真实数据，无需改代码。"
    )
else:
    st.success(f"✅ 已加载本地数据集：`{source_name}`，共 {len(df_all)} 条观测。")

with st.sidebar:
    st.header("筛选条件")

    regions = st.multiselect(
        "区域（可多选）", ["东部", "中部", "西部"], default=["东部", "中部", "西部"],
        help="按国家统计局常用的东、中、西三大地带划分",
    )
    if not regions:
        regions = ["东部", "中部", "西部"]
        st.caption("未选择区域，已默认使用全部区域。")

    available = set(df_all["地区"])
    pool = [p for r in regions for p in REGION_PROVINCES[r] if p in available]
    if not pool:
        st.error("所选区域在数据集中没有省份，请放宽区域范围。")
        st.stop()

    # 省份候选池由“区域”决定，区域组合一变，控件 key 就变，
    # 让省份多选框重新初始化为该区域的代表省份（否则只会剩下交集省份）。
    REPRESENTATIVE = {"东部": ["北京", "上海", "广东"],
                      "中部": ["湖北", "河南"],
                      "西部": ["四川", "内蒙古", "重庆"]}
    preferred = [p for r in regions for p in REPRESENTATIVE[r] if p in pool][:6]
    provinces = st.multiselect(
        "省份（可多选）", pool,
        default=preferred or pool[:3],
        key="prov_pick_" + "_".join(regions),
        help="图表中的时序与散点只展示所选省份",
    )
    if not provinces:
        provinces = pool
        st.caption("未选择省份，已默认使用所选区域内的全部省份。")

    year_range = st.slider(
        "年份区间（滑动）", YEAR_START, YEAR_END, (YEAR_START, YEAR_END),
        help="控制时序图与散点图的时间范围",
    )
    y0, y1 = year_range

    year_options = list(range(y1, y0 - 1, -1))
    # 年份区间一变，候选年份就变，用带区间标识的 key 重新初始化，默认选区间最大年
    year_pick = st.selectbox(
        "分析年份（用于地图与排名）", year_options,
        key=f"year_pick_{y0}_{y1}",
    )

    map_indicator = st.selectbox("地图/排名指标", list(INDICATORS.keys()), index=0)
    scatter_y = st.selectbox("散点图 Y 轴指标", [f"{c}占比" for c in CATS], index=0)

    st.divider()
    st.caption("模块2：筛选条件变化后，下方全部图表与表格同步刷新。")

# 当前选择子集
cur = df_all[(df_all["地区"].isin(provinces)) &
             (df_all["年份"].between(y0, y1))].copy()
if cur.empty:
    st.info("当前筛选条件下没有样本，请放宽年份或省份范围。")
    st.stop()

long_df = cur.melt(
    id_vars=["地区", "年份", "区域"],
    value_vars=[f"{c}占比" for c in CATS],
    var_name="消费类别", value_name="占比",
)
long_df["消费类别"] = long_df["消费类别"].str.replace("占比", "", regex=False)

# ============================================================
# 顶部指标卡（覆盖率自检 + 关键数字）
# ============================================================
year_now = df_all[df_all["年份"] == year_pick]

c1, c2, c3, c4 = st.columns(4)
c1.metric("样本数 / 理论 372", f"{len(df_all)}")
c2.metric("覆盖省份", f"{df_all['地区'].nunique()} 个")
c3.metric("覆盖年份", f"{df_all['年份'].nunique()} 年")
engel_now = year_now["恩格尔系数"].mean()
c4.metric(f"{year_pick} 年全国平均恩格尔系数",
          f"{engel_now:.1%}" if pd.notna(engel_now) else "—")

if n_missing or len(dropped):
    msg = f"数据质量提示：原始表中有 {n_missing} 行存在关键字段缺失，清洗时剔除 {len(dropped)} 行无效样本（不影响程序运行）。"
    if is_demo:
        msg += " 可在「数据说明」中查看字段模板。"
    st.info(msg)

# ============================================================
# 3. 模块3：时序变迁可视化
# ============================================================
st.subheader("一、消费结构的时序变迁（2013–2024）")

left, right = st.columns(2)

with left:
    # 省份集合一变，候选省份就变，key 随集合变化以保证默认为第一个省份
    focus = st.selectbox(
        "堆叠面积图：查看单个省份的内部结构", provinces,
        key="focus_prov_" + "_".join(provinces),
    )
    sub = long_df[long_df["地区"] == focus]
    if sub.empty:
        st.info("该省份在所选年份区间内没有数据。")
    else:
        fig = px.area(
            sub, x="年份", y="占比", color="消费类别",
            category_orders={"消费类别": CATS},
            color_discrete_sequence=COLOR_SEQ,
            title=f"{focus}：八大类消费占比构成",
        )
        fig.update_layout(
            template="plotly_white", height=430,
            yaxis_tickformat=".0%", yaxis_title="占总消费支出比重",
            xaxis_title="年份", legend_title="消费类别",
            legend=dict(orientation="h", y=-0.26, x=0),
            margin=dict(l=10, r=10, t=48, b=70),
        )
        st.plotly_chart(fig, width="stretch")

with right:
    fig2 = px.line(
        cur, x="年份", y="恩格尔系数", color="地区", markers=True,
        color_discrete_sequence=COLOR_SEQ,
        title="恩格尔系数时序变化（所选省份）",
    )
    avg = cur.groupby("年份", as_index=False)["恩格尔系数"].mean()
    fig2.add_trace(go.Scatter(
        x=avg["年份"], y=avg["恩格尔系数"], mode="lines",
        name="所选省份均值", line=dict(color="#888", dash="dash", width=2),
    ))
    fig2.update_layout(
        template="plotly_white", height=430,
        yaxis_tickformat=".0%", yaxis_title="恩格尔系数（食品烟酒占比）",
        xaxis_title="年份", legend_title="省份",
        legend=dict(orientation="h", y=-0.26, x=0),
        margin=dict(l=10, r=10, t=48, b=70),
    )
    st.plotly_chart(fig2, width="stretch")

st.caption("读法：面积图看一个省份「钱花在哪」的结构变化；折线看不同省份食品支出比重的相对高低与收敛趋势。")

# ============================================================
# 4. 模块4：省级空间可视化
# ============================================================
st.subheader(f"二、{year_pick} 年省域空间分布")

col_name = INDICATORS[map_indicator]

# —— R3 降级预案：优先地图，没有边界文件就用排序条形图 ——
GEO_CANDIDATES = [
    os.path.join(BASE_DIR, "china_provinces.geojson"),
    os.path.join(BASE_DIR, "data", "china_provinces.geojson"),
    os.path.join(BASE_DIR, "china.geojson"),
]


def _norm_name(name: str) -> str:
    """把“北京市/内蒙古自治区/广西壮族自治区”统一成“北京/内蒙古/广西”，用于地图名称匹配"""
    s = str(name)
    for suffix in ["维吾尔自治区", "壮族自治区", "回族自治区", "特别行政区",
                   "自治区", "省", "市", "地区"]:
        if s.endswith(suffix):
            s = s[:-len(suffix)]
            break
    return s.strip()


def _load_geojson():
    for path in GEO_CANDIDATES:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    return None


geo = _load_geojson()
year_df = df_all[df_all["年份"] == year_pick]

if geo is not None:
    try:
        features = geo.get("features", [])
        keys = [k for k in features[0].get("properties", {}).keys()] if features else []
        id_key = next((k for k in ["name", "NAME", "省", "name_zh"] if k in keys), keys[0])
        geo_names = {_norm_name(ft["properties"].get(id_key)): ft["properties"].get(id_key)
                     for ft in features}
        year_df = year_df.copy()
        year_df["地图名称"] = year_df["地区"].map(lambda p: geo_names.get(_norm_name(p)))
        plot_df = year_df.dropna(subset=["地图名称"])

        fig_map = px.choropleth(
            plot_df, locations="地图名称", color=col_name,
            geojson=geo, featureidkey=f"properties.{id_key}",
            hover_name="地区", hover_data={"人均可支配收入": ":,.0f", col_name: ":.2%"},
            color_continuous_scale="RdYlGn_r",
            title=f"{year_pick} 年各省 {map_indicator}",
        )
        fig_map.update_geos(fitbounds="locations", visible=False)
        fig_map.update_layout(
            template="plotly_white", height=520, margin=dict(l=0, r=0, t=48, b=0),
            coloraxis_colorbar=dict(tickformat=".0%", title="占比"),
        )
        st.plotly_chart(fig_map, width="stretch")
        if len(plot_df) < len(year_df):
            st.caption(f"提示：{len(year_df) - len(plot_df)} 个省份名称未能与地图边界匹配，已跳过绘制。")
    except Exception as e:
        st.warning(f"地图渲染失败（{type(e).__name__}），已按风险预案降级为分省排序条形图。")
        geo = None

if geo is None:
    bar_df = year_df.sort_values(col_name, ascending=True)
    fig_bar = px.bar(
        bar_df, x=col_name, y="地区", orientation="h",
        color=col_name, color_continuous_scale="RdYlGn_r",
        hover_data={"人均可支配收入": ":,.0f"},
        title=f"{year_pick} 年各省 {map_indicator}（分省排序）",
    )
    fig_bar.update_layout(
        template="plotly_white", height=max(480, 18 * len(bar_df)),
        xaxis_tickformat=".0%", yaxis_title="", xaxis_title="占比",
        coloraxis_showscale=False, margin=dict(l=10, r=10, t=48, b=10),
    )
    st.plotly_chart(fig_bar, width="stretch")
    st.caption(
        "说明：未检测到中国省级边界文件（`china_provinces.geojson`），按开题报告风险预案 R3，"
        "已自动降级为「分省排序条形图」，空间对比能力保留。把 GeoJSON 放到项目根目录后，"
        "刷新页面即自动切换为地图热力图。"
    )

# ============================================================
# 5. 模块5：收入与消费结构的相关性
# ============================================================
st.subheader("三、收入水平与消费结构的关系")

sc = cur.dropna(subset=["人均可支配收入", scatter_y])
fig_sc = px.scatter(
    sc, x="人均可支配收入", y=scatter_y,
    color="区域", hover_name="地区",
    hover_data={"年份": True, "人均可支配收入": ":,.0f", scatter_y: ":.2%"},
    color_discrete_sequence=COLOR_SEQ,
    title=f"人均可支配收入 vs {scatter_y.replace('占比', '')}占比（{y0}–{y1}）",
)
if len(sc) >= 3 and sc["人均可支配收入"].std(ddof=0) > 0 and sc[scatter_y].std(ddof=0) > 0:
    x = sc["人均可支配收入"].to_numpy(dtype=float)
    y = sc[scatter_y].to_numpy(dtype=float)
    k, b = np.polyfit(x, y, 1)
    xs = np.linspace(x.min(), x.max(), 100)
    fig_sc.add_trace(go.Scatter(
        x=xs, y=k * xs + b, mode="lines", name="线性趋势",
        line=dict(color="#333", dash="dash", width=2),
    ))
    r = float(np.corrcoef(x, y)[0, 1])
    fig_sc.add_annotation(
        x=0.02, y=0.97, xref="paper", yref="paper", showarrow=False,
        text=f"相关系数 r = {r:.2f}（n={len(sc)}）",
        bgcolor="rgba(255,255,255,0.85)", font=dict(size=12),
    )
else:
    st.caption("当前样本的取值没有变化或不足 3 条，暂不绘制趋势线与相关系数。")

fig_sc.update_layout(
    template="plotly_white", height=470,
    xaxis_title="人均可支配收入（元）", yaxis_title="占消费总支出比重",
    yaxis_tickformat=".0%", legend_title="区域",
    margin=dict(l=10, r=10, t=48, b=10),
)
st.plotly_chart(fig_sc, width="stretch")
st.caption("注意：相关关系不等于因果关系；横轴为名义收入，未做价格平减，仅作描述性观察。")

# ============================================================
# 6. 模块6：数据表格展示
# ============================================================
st.subheader("四、筛选后的面板数据预览")

show_cols = (["地区", "区域", "年份", "人均可支配收入", "消费总支出"]
             + CATS + ["恩格尔系数"])
table = cur[show_cols].sort_values(["年份", "地区"]).reset_index(drop=True)
table["恩格尔系数"] = table["恩格尔系数"].round(4)

st.dataframe(
    table, width="stretch", hide_index=True,
    column_config={
        "人均可支配收入": st.column_config.NumberColumn(format="%.0f"),
        "消费总支出": st.column_config.NumberColumn(format="%.0f"),
        "恩格尔系数": st.column_config.ProgressColumn(
            "恩格尔系数", min_value=0, max_value=1, format="%.2f"
        ),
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

# ============================================================
# 7. 数据说明与接入指引
# ============================================================
with st.expander("📄 数据说明 / 如何接入真实统计年鉴数据"):
    st.markdown(f"""
**当前数据来源**：{source_name}

**字段要求**（列名可以是「食品烟酒支出」「食品烟酒(元)」这类写法，程序会自动识别）：

| 列名 | 说明 |
| --- | --- |
| 地区 | 省级名称，如「北京」「内蒙古」 |
| 年份 | 2013–2024 的整数 |
| 人均可支配收入 | 元，名义值 |
| 食品烟酒 / 衣着 / 居住 / 生活用品及服务 / 交通通信 / 教育文化娱乐 / 医疗保健 / 其他用品及服务 | 八大类人均消费支出（元） |

**接入方式**：把整理好的 csv 命名为 `消费面板数据.csv`，放在项目根目录或 `data/` 子目录，
重启 `streamlit run app.py` 即可，代码无需改动。

**口径与边界**（对齐开题报告 3.4「不做清单」）：
1. 不做预测建模，只做历史描述性可视化；
2. 只用省级汇总数据，不引入地市、县级数据；
3. 城镇与农村合并为全省居民口径；
4. 使用年鉴名义值，不做 CPI 平减；
5. 不含港澳台，理论样本 31 省 × 12 年 = 372 条。
""")
    if is_demo:
        template = pd.DataFrame(columns=["地区", "年份", "人均可支配收入"] + CATS)
        st.download_button(
            "⬇️ 下载空白数据模板",
            data=template.to_csv(index=False).encode("utf-8-sig"),
            file_name="消费面板数据_模板.csv",
            mime="text/csv",
        )

st.divider()
st.caption("时空透镜 · 数据分析与可视化个人项目 · 高方圆 42516032 · 西南财经大学")

