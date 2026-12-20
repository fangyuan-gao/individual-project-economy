import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="时空透镜",
    page_icon="🔍",
    layout="wide"
)

@st.cache_data
def load_data():
    # 内置样例数据，字段完全匹配你原来的要求，直接运行
    data = [
        {"province":"四川","year":2018,"food":6000,"clothes":1200,"reside":4500,"daily":1800,"traffic":2200,"edu_culture":2500,"health":1600,"other":900},
        {"province":"四川","year":2019,"food":6300,"clothes":1250,"reside":4800,"daily":1900,"traffic":2400,"edu_culture":2700,"health":1750,"other":950},
        {"province":"四川","year":2020,"food":6100,"clothes":1100,"reside":5000,"daily":1750,"traffic":2000,"edu_culture":2100,"health":1900,"other":800},
        {"province":"江苏","year":2018,"food":7200,"clothes":1500,"reside":6200,"daily":2400,"traffic":3100,"edu_culture":3300,"health":2000,"other":1200},
        {"province":"江苏","year":2019,"food":7500,"clothes":1550,"reside":6600,"daily":2550,"traffic":3400,"edu_culture":3600,"health":2200,"other":1300},
    ]
    df = pd.DataFrame(data)

    required_cols = {"province", "year", "food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"}
    if not required_cols.issubset(df.columns):
        st.error("❌ 字段缺失！")
        st.stop()

    df["total_consume"] = df[
        ["food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"]
    ].sum(axis=1)
    df["engel"] = df["food"] / df["total_consume"]
    df["develop_consume"] = df["reside"] + df["traffic"] + df["edu_culture"] + df["health"]
    df["upgrade_ratio"] = df["develop_consume"] / df["total_consume"]
    return df

df = load_data()
consume_cols = ["food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"]

st.sidebar.title("🔍 时空透镜导航")
page = st.sidebar.radio(
    "选择分析板块",
    [
        "📌 项目概述",
        "📊 数据探索与质量检验",
        "⏱️ 全国时序演化与消费升级",
        "🗺️ 省域空间分布与对比",
        "🎛️ 多省份动态对比",
        "🔗 消费支出相关性分析",
        "📝 研究结论与讨论"
    ]
)

if page == "📌 项目概述":
    st.title("时空透镜：中国省域居民消费结构演化解析")
    st.subheader("基于面板数据的消费升级时空异质性探索")
    col1, col2 = st.columns([3, 2])
    with col1:
        st.markdown("""
        ### 研究背景
        消费是内需驱动的重要抓手。随着经济持续增长，我国居民消费结构由生存型消费逐步转向发展型、享受型消费。
        区域发展不均衡使得各省消费升级节奏差异明显，本项目利用省级面板数据从时间、空间、关联多个角度探索消费模式差异。

        ### 研究路径
        1. 数据校验与探索性分析
        2. 时序维度：追踪全国消费结构变迁、恩格尔系数、消费升级指数趋势
        3. 空间维度：横向对比各省消费特征
        4. 关联分析：挖掘各类消费支出的联动关系
        """)
    with col2:
        st.info("""
        ✅ 指标说明
        - **恩格尔系数**：食品支出 / 总消费
        - **消费升级占比**：发展享受型消费（居住、交通通信、教育文娱、医疗保健）/总消费
        - 当前：内置测试数据；后续替换为真实面板数据
        """)

elif page == "📊 数据探索与质量检验":
    st.title("📊 数据探索与质量检验")
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("样本预览")
        st.dataframe(df.head(8))
    with col_b:
        st.subheader("基础统计信息")
        st.metric("总样本条数", f"{df.shape[0]}")
        st.metric("省份数量", f"{df['province'].nunique()}")
        st.metric("时间跨度", f"{df['year'].min()} — {df['year'].max()}")

    st.subheader("描述性统计")
    st.dataframe(df.describe())

    st.subheader("缺失值检测")
    missing = df.isnull().sum()
    st.dataframe(missing)

elif page == "⏱️ 全国时序演化与消费升级":
    st.title("⏱️ 全国时序演化与消费升级")
    st.markdown("聚合均值，观察长期消费结构变迁")
    national = df.groupby("year").agg({
        "food": "mean",
        "clothes": "mean",
        "reside": "mean",
        "daily": "mean",
        "traffic": "mean",
        "edu_culture": "mean",
        "health": "mean",
        "other": "mean",
        "engel": "mean",
        "upgrade_ratio": "mean"
    }).reset_index()
    st.line_chart(national, x="year", y=["engel", "upgrade_ratio"])
    st.success("解读：恩格尔系数下降、发展享受消费占比上升，是消费升级典型特征。")

elif page == "🗺️ 省域空间分布与对比":
    st.title("🗺️ 省域空间分布与对比")
    latest_year = df["year"].max()
    st.subheader(f"{latest_year} 年各省恩格尔系数排序")
    df_latest = df[df["year"] == latest_year].copy()
    df_latest = df_latest.sort_values("engel")
    st.bar_chart(df_latest, x="province", y="engel")

elif page == "🎛️ 多省份动态对比":
    st.title("🎛️ 多省份动态对比面板")
    prov_all = sorted(df["province"].unique())
    selected_provs = st.multiselect("选择多个省份对比", prov_all, default=[prov_all[0]])
    if selected_provs:
        sub = df[df["province"].isin(selected_provs)]
        st.line_chart(sub, x="year", y="upgrade_ratio", color="province")

elif page == "🔗 消费支出相关性分析":
    st.title("🔗 消费支出相关性")
    corr = df[consume_cols].corr()
    st.dataframe(corr)

elif page == "📝 研究结论与讨论":
    st.title("📝 研究结论与讨论")
    st.markdown("""
    ### 主要结论
    1. 时间维度：整体恩格尔系数持续下降，发展享受型消费占比稳步上升，消费升级趋势明显。
    2. 空间维度：省际异质性突出，发达地区消费升级指数更高；部分省份消费结构仍偏向生存型消费。
    3. 关联特征：不同消费品类之间存在联动关系。

    ### 研究局限
    - 当前为测试数据；正式版本替换真实面板数据
    - 属于探索可视化，暂未构建计量模型识别因果关系

    ### 拓展方向
    后续可以增加聚类、面板回归等实证分析模块。
    """)
