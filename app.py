# -*- coding: utf-8 -*-
"""
时空透镜：中国省域居民消费结构演化解析
—— 数据分析与可视化 个人项目（高方圆 42516032）

零额外依赖版：只使用 Streamlit 自带的图表能力 + Pandas，
不需要在仓库里新增 requirements.txt，也不需要安装 Plotly，
上传 app.py 到 GitHub 后由 Streamlit Cloud 直接运行即可。

六个模块：
    模块1 数据预处理    模块2 交互筛选控件    模块3 时序变迁可视化
    模块4 省级空间可视化 模块5 相关性分析      模块6 数据表格展示
"""

import inspect
import os
import random

import streamlit as st

# Streamlit 自带 pandas，无需额外安装；万一缺失也给一句人话提示
try:
    import pandas as pd
except ModuleNotFoundError:
    st.error("缺少 pandas。Streamlit 默认环境自带 pandas，请检查是否误删了依赖。")
    st.stop()

st.set_page_config(page_title="时空透镜", page_icon="🔍", layout="wide")

# ============================================================
# 0. 基础配置：八大类消费、东中西三大区域、省会坐标
# ============================================================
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

YEAR_START, YEAR_END = 2013, 2024

INDICATORS = {
    "恩格尔系数（食品烟酒占比）": "恩格尔系数",
    "居住消费占比": "居住占比",
    "教育文化娱乐占比": "教育文化娱乐占比",
    "交通通信占比": "交通通信占比",
    "医疗保健占比": "医疗保健占比",
}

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

def has_param(fn, name):
    return name in inspect.signature(fn).parameters


def wide(chart_fn, data, **kwargs):
    """兼容不同 Streamlit 版本：新版用 width="stretch"，老版退化为 use_container_width"""
    try:
        return chart_fn(data, width="stretch", **kwargs)
    except TypeError:
        return chart_fn(data, use_container_width=True, **kwargs)


SHORT = {"生活用品及服务": "生活用品", "教育文化娱乐": "文教娱乐", "其他用品及服务": "其他"}

REGION_COLORS = {"东部": "#1f77b4", "中部": "#2ca02c", "西部": "#ff7f0e", "其他": "#7f7f7f"}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_CANDIDATES = [
    os.path.join(BASE_DIR, "data", "消费面板数据.csv"),
    os.path.join(BASE_DIR, "data", "全国31省居民消费面板数据.csv"),
    os.path.join(BASE_DIR, "消费面板数据.csv"),
]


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
    """统一列名：地区、年份、人均可支配收入、八大类（可带“支出/元”等后缀）"""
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
    """总支出、八大类占比、恩格尔系数；无效样本剔除并统计"""
    df = df.copy()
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

st.title("🔍 时空透镜：中国省域居民消费结构演化解析")
st.caption(f"{y_min}–{y_max} 年 {n_prov} 省（自治区、直辖市）居民八大类消费面板数据的交互式可视化"
           "｜数据来源：国家统计局《中国统计年鉴》分地区居民人均消费支出构成表"
           "｜全省居民合并口径、名义值、不含港澳台")

if is_demo:
    st.warning("⚠️ 当前为**内置示例数据**（按合理量级模拟，**不是真实统计值**），仅用于验证功能。"
               "把整理好的 csv 命名为 `消费面板数据.csv` 放到项目根目录，页面会自动使用真实数据。")
else:
    st.success(f"✅ 已加载本地数据集：`{source_name}`，共 {len(df_all)} 条观测。")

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
        help="图表中的时序与散点只展示所选省份",
    )
    if not provinces:
        provinces = pool
        st.caption("未选择省份，已默认使用所选区域内的全部省份。")

    y0, y1 = st.slider("年份区间（滑动）", y_min, y_max, (y_min, y_max))
    options = list(range(y1, y0 - 1, -1))
    year_pick = st.selectbox("分析年份（用于空间分布）", options,
                             key=f"year_{y0}_{y1}")
    map_indicator = st.selectbox("空间分布指标", list(INDICATORS.keys()), index=0)
    scatter_y = st.selectbox("散点图 Y 轴指标", [f"{c}占比" for c in CATS], index=0)

    st.divider()
    st.caption("筛选条件变化后，下方全部图表与表格同步刷新。")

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

# 顶部指标卡
year_now = df_all[df_all["年份"] == year_pick]
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"样本数 / 理论 {theoretical}", f"{len(df_all)}")
c2.metric("覆盖省份", f"{df_all['地区'].nunique()} 个")
c3.metric("覆盖年份", f"{df_all['年份'].nunique()} 年")
engel_now = year_now["恩格尔系数"].mean()
c4.metric(f"{year_pick} 年全国平均恩格尔系数",
          f"{engel_now:.1%}" if pd.notna(engel_now) else "—")

if n_missing or len(dropped):
    st.info(f"数据质量提示：原始表中有 {n_missing} 行关键字段缺失，清洗时剔除 {len(dropped)} 行无效样本，"
            "图表只使用有效样本，程序不会中断。")

# ============================================================
# 3. 模块3：时序变迁
# ============================================================
st.subheader(f"一、消费结构的时序变迁（{y_min}–{y_max}）")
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

# ============================================================
# 4. 模块4：省级空间分布
# ============================================================
st.subheader(f"二、{year_pick} 年省域空间分布")

col_name = INDICATORS[map_indicator]
year_df = df_all[df_all["年份"] == year_pick].copy()
year_df["纬度"] = year_df["地区"].map(lambda p: CAPITAL_COORDS.get(p, (None, None))[0])
year_df["经度"] = year_df["地区"].map(lambda p: CAPITAL_COORDS.get(p, (None, None))[1])
map_df = year_df.dropna(subset=["纬度", "经度"])

st.caption("气泡位置为省会城市，颜色区分东/中/西部，气泡大小代表该指标数值高低（未加载地图边界，采用点位示意）。"
           "若地图区域空白（浏览器禁用 WebGL 时会出现），可直接看下方排序图。")
vmin, vmax = map_df[col_name].min(), map_df[col_name].max()
span = (vmax - vmin) if vmax > vmin else 1
map_df["气泡"] = 18 + (map_df[col_name] - vmin) / span * 26
map_df["区域色"] = map_df["区域"].map(REGION_COLORS).fillna("#7f7f7f")
try:
    st.map(map_df, latitude="纬度", longitude="经度", size="气泡", color="区域色")
except Exception:
    # 老版本 Streamlit 的 st.map 不支持 color/size，退化为普通点位图
    st.map(map_df, latitude="纬度", longitude="经度")

rank = (year_df[["地区", "区域", col_name, "人均可支配收入"]]
        .sort_values(col_name, ascending=False).reset_index(drop=True))
st.caption(f"{year_pick} 年各省 {map_indicator} 排序")
rank_plot = rank.assign(**{"占比（%）": (rank[col_name] * 100).round(1)})
try:
    st.bar_chart(rank_plot, x="地区", y="占比（%）", horizontal=True, sort=False,
                 height=max(520, 22 * len(rank_plot)))
except Exception:
    wide(st.dataframe, rank.reset_index(drop=True), hide_index=True,
        column_config={
            col_name: st.column_config.ProgressColumn(
                map_indicator, min_value=0, max_value=1, format="%.3f"),
            "人均可支配收入": st.column_config.NumberColumn(format="%.0f"),
        },
    )

# ============================================================
# 5. 模块5：收入与消费结构的关系
# ============================================================
st.subheader("三、收入水平与消费结构的关系")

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
st.caption("横轴为名义收入，未做 CPI 平减；纵轴为占总消费支出比重，仅作描述性观察。")

# ============================================================
# 6. 模块6：数据表格
# ============================================================
st.subheader("四、筛选后的面板数据预览")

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

# ============================================================
# 7. 数据说明
# ============================================================
with st.expander("📄 数据说明 / 如何接入真实统计年鉴数据"):
    st.markdown(f"""
**当前数据来源**：{source_name}
（国家统计局《中国统计年鉴》2015—2025 年“分地区居民人均消费支出（当年）”表，逐省八大类支出）

**字段要求**（列名写「食品烟酒支出」「居住(元)」等都能自动识别）：

| 列名 | 说明 |
| --- | --- |
| 地区 | 省级名称，如「北京」「内蒙古」 |
| 年份 | 2014–2024 的整数 |
| 人均可支配收入 | 元，名义值 |
| 八大类消费支出 | 食品烟酒 / 衣着 / 居住 / 生活用品及服务 / 交通通信 / 教育文化娱乐 / 医疗保健 / 其他用品及服务 |

**接入方式**：把 csv 命名为 `消费面板数据.csv` 放在仓库根目录（或 `data/` 子目录），
重新部署后自动使用，代码无需改动。

**口径与边界**（对齐开题报告 3.4「不做清单」）：
1. 不做预测，只做历史描述性可视化；
2. 只用省级汇总数据，不引入地市、县级数据；
3. 城镇与农村合并为全省居民口径；
4. 使用年鉴名义值，不做 CPI 平减；
5. 不含港澳台；2013 年《中国统计年鉴》只发布城乡分列口径，没有全省居民八大类分省数据，因此实际区间为 2014–2024 年（31 省 × 11 年 = 341 条），符合开题报告风险预案 R1 的时间降级。
""")
    if is_demo:
        st.download_button(
            "⬇️ 下载空白数据模板",
            data=pd.DataFrame(columns=["地区", "年份", "人均可支配收入"] + CATS)
                   .to_csv(index=False).encode("utf-8-sig"),
            file_name="消费面板数据_模板.csv",
            mime="text/csv",
        )

st.divider()
st.caption("时空透镜 · 数据分析与可视化个人项目 · 高方圆 42516032 · 西南财经大学")
