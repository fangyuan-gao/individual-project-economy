import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="时空透镜",
    page_icon="🔍",
    layout="wide"
)

@st.cache_data
def load_data():
    # 这里后续替换成读取真实csv：df = pd.read_csv("consumption_panel.csv", encoding="utf-8")
    # 下面仅为占位，等真实数据到位再替换
    df = pd.read_csv("consumption_panel.csv", encoding="utf-8")
    required_cols = {"province", "year", "food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"}
    if not required_cols.issubset(df.columns):
        st.error("❌ 数据缺少必要字段！")
        st.stop()
    df["total_consume"] = df[
        ["food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"]
    ].sum(axis=1)
    df["engel"] = df["food"] / df["total_consume"]
    df["develop_consume"] = df["reside"] + df["traffic"] + df["edu_culture"] + df["health"]
    df["upgrade_ratio"] = df["develop_consume"] / df["total_consume"]
    return df

try:
    df = load_data()
except FileNotFoundError:
    st.error("⚠️ 请上传包含全部省份真实数据的 consumption_panel.csv 到仓库根目录！")
    st.stop()

consume_cols = ["food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"]

# 侧边导航 + 筛选器
st.sidebar.title("🔍 时空透镜导航")
page = st.sidebar.radio(
    "选择分析板块",
    [
        "📌 项目概述",
        "📊 数据探索与质量检验",
        "⏱️ 时序演化与消费升级",
        "🗺️ 省域空间分布对比",
        "🎛️ 多省份对比时序图",
        "🔗 消费支出相关性分析",
        "📝 研究结论与讨论"
    ]
)
st.sidebar.divider()
st.sidebar.subheader("筛选面板")
min_y, max_y = int(df["year"].min()), int(df["year"].max())
year_range = st.sidebar.slider("时间范围", min_value=min_y, max_value=max_y, value=(min_y, max_y))
prov_list = sorted(df["province"].unique())
selected_provinces = st.sidebar.multiselect("勾选需要对比的省份", options=prov_list, default=prov_list)

df_filtered = df[
    (df["year"] >= year_range[0]) &
    (df["year"] <= year_range[1]) &
    (df["province"].isin(selected_provinces))
]

if page == "📌 项目概述":
    st.title("时空透镜：中国省域居民消费结构演化解析")
    st.subheader("基于面板数据的消费升级时空异质性探索")
    c1, c2 = st.columns([3,2])
    with c1:
        st.markdown("""
        ### 研究背景
        消费是内需驱动的重要抓手。随着经济持续增长，我国居民消费结构由生存型消费逐步转向发展型、享受型消费。
        区域发展不均衡使得各省消费升级节奏差异明显，本项目利用省级面板数据从时间、空间、关联多个角度探索消费模式差异。

        ### 研究路径
        1. 数据校验与探索性分析
        2. 时序维度：追踪消费结构变迁、恩格尔系数、消费升级指数趋势
        3. 空间维度：横向多省份对比
        4. 关联分析：挖掘各类消费支出的联动关系
        """)
    with c2:
        st.info("""
        ✅ 指标说明
        - **恩格尔系数**：食品支出 / 总消费
        - **消费升级占比**：发展享受型消费（居住、交通通信、教育文娱、医疗保健）/总消费
        - 数据来源：外部真实统计面板数据
        """)

elif page == "📊 数据探索与质量检验":
    st.title("📊 数据探索与质量检验")
    st.caption("结果跟随侧边时间、省份筛选联动")
    ca, cb = st.columns(2)
    with ca:
        st.subheader("样本预览")
        st.dataframe(df_filtered.head(12))
    with cb:
        st.subheader("统计概况")
        st.metric("筛选后样本量", df_filtered.shape[0])
        st.metric("选中省份数", df_filtered["province"].nunique())
        st.metric("选定时间区间", f"{year_range[0]} — {year_range[1]}")
    st.subheader("描述统计")
    st.dataframe(df_filtered.describe())
    st.subheader("缺失值统计")
    st.dataframe(df_filtered.isnull().sum())

elif page == "⏱️ 时序演化与消费升级":
    st.title("⏱️ 时序演化与消费升级")
    st.caption("按年份聚合选中省份均值")
    if df_filtered.empty:
        st.warning("当前筛选没有数据，请调整侧边筛选条件！")
    else:
        agg_year = df_filtered.groupby("year")[["engel","upgrade_ratio"]].mean().reset_index()
        st.line_chart(agg_year, x="year", y=["engel","upgrade_ratio"])

elif page == "🗺️ 省域空间分布对比":
    st.title("🗺️ 省域空间分布对比")
    if df_filtered.empty:
        st.warning("当前筛选没有数据！")
    else:
        latest = df_filtered["year"].max()
        df_latest = df_filtered[df_filtered["year"] == latest].sort_values("engel")
        st.subheader(f"{latest} 年各省恩格尔系数对比")
        st.bar_chart(df_latest, x="province", y="engel")

elif page == "🎛️ 多省份对比时序图":
    st.title("🎛️ 多省份对比时序图")
    st.caption("可自由勾选省份，观察各省消费升级占比随时间变化")
    if df_filtered.empty:
        st.warning("当前筛选没有数据！")
    else:
        st.line_chart(df_filtered, x="year", y="upgrade_ratio", color="province")

elif page == "🔗 消费支出相关性分析":
    st.title("🔗 消费支出相关性分析")
    if len(df_filtered) < 3:
        st.warning("样本过少，无法稳定计算相关矩阵")
    else:
        corr = df_filtered[consume_cols].corr()
        st.dataframe(corr)

elif page == "📝 研究结论与讨论":
    st.title("📝 研究结论与讨论")
    st.markdown("""
    ### 主要结论
    1. 时间维度：整体恩格尔系数持续下降，发展享受型消费占比稳步上升，消费升级趋势明显。
    2. 空间维度：省际异质性突出，不同省份消费升级进度存在差距。
    3. 关联特征：各项消费支出之间存在联动关系。

    ### 研究局限
    分析结果依赖官方统计面板数据；本可视化是探索性分析，不代表严谨计量结论。
    """)
