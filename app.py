import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

# ========= 页面配置（必须在最前面） =========
st.set_page_config(
    page_title="时空透镜",
    page_icon="🔍",
    layout="wide"
)

# 中文显示
plt.rcParams['font.sans-serif'] = ['WenQuanYi Zen Hei']
plt.rcParams['axes.unicode_minus'] = False

# ========= 加载并预处理数据 =========
@st.cache_data
def load_data():
    df = pd.read_csv("consumption_panel.csv")
    # 构造衍生指标
    df["total_consume"] = df[
        ["food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"]
    ].sum(axis=1)
    df["engel"] = df["food"] / df["total_consume"]
    # 发展享受型消费：居住、交通通信、教育文娱、医疗保健
    df["develop_consume"] = df["reside"] + df["traffic"] + df["edu_culture"] + df["health"]
    df["upgrade_ratio"] = df["develop_consume"] / df["total_consume"]
    return df

df = load_data()

# ========= 侧边导航 =========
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
        "🧩 Kmeans省份消费模式聚类",
        "📝 研究结论与讨论"
    ]
)

# ===================== 1. 项目概述 =====================
if page == "📌 项目概述":
    st.title("时空透镜：中国省域居民消费结构演化解析")
    st.subheader("基于面板数据的消费升级时空异质性研究")

    col1, col2 = st.columns([3, 2])
    with col1:
        st.markdown("""
        ### 研究背景
        消费是拉动内需、畅通国内大循环的核心抓手。伴随经济增长，我国居民消费由生存型逐步转向发展型、享受型。
        但我国区域发展不均衡，各省收入水平、资源禀赋、产业结构差异明显，消费升级进程存在显著时空差异。

        ### 研究思路
        本项目以省级居民消费面板数据为基础，沿着「时间演化—空间分布—关联关系—模式聚类」的路径开展探索性数据分析：
        1. 时序维度：追踪全国消费结构变迁、恩格尔系数、消费升级指数长期趋势
        2. 空间维度：横向比较各省消费差异，可视化空间分布
        3. 关联维度：探究不同消费类别之间的联动关系
        4. 聚类挖掘：自动识别差异化的消费模式梯队
        """)
    with col2:
        st.info("""
        ✅ 指标说明
        - **恩格尔系数**：食品支出占总消费比重，越低代表生活水平越高
        - **消费升级占比**：发展享受型消费（居住、交通通信、教育文化娱乐、医疗保健）/总消费
        - 数据来源：国家统计局年度分省居民人均消费支出
        """)

# ===================== 2. 数据探索与质量检验 =====================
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

    st.subheader("异常值探查：总消费支出箱线图")
    fig, ax = plt.subplots(figsize=(8, 3))
    sns.boxplot(data=df, x="total_consume", ax=ax)
    ax.set_title("居民总消费支出箱线图")
    st.pyplot(fig)

# ===================== 3. 全国时序演化与消费升级 =====================
elif page == "⏱️ 全国时序演化与消费升级":
    st.title("⏱️ 全国时序演化与消费升级")
    st.markdown("聚合全国均值，观察长期消费结构变迁")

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

    consume_cols = ["food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"]
    ratio = national[consume_cols].div(national[consume_cols].sum(axis=1), axis=0) * 100

    fig1, ax1 = plt.subplots(figsize=(10, 5))
    ax1.stackplot(
        national["year"],
        ratio.T,
        labels=["食品烟酒", "衣着", "居住", "生活用品", "交通通信", "教育文娱", "医疗保健", "其他"],
        alpha=0.75
    )
    ax1.set_title("全国各类消费支出占比堆叠面积图")
    ax1.set_xlabel("年份")
    ax1.set_ylabel("占比（%）")
    ax1.legend(loc="upper left")
    st.pyplot(fig1)

    fig2, ax2 = plt.subplots(figsize=(10, 4))
    ax2.plot(national["year"], national["engel"], marker="o", label="恩格尔系数")
    ax2.plot(national["year"], national["upgrade_ratio"], marker="s", label="发展享受型消费占比")
    ax2.set_title("恩格尔系数与消费升级指数时序对比")
    ax2.set_xlabel("年份")
    ax2.grid(alpha=0.3)
    ax2.legend()
    st.pyplot(fig2)

    st.success("解读：恩格尔系数下行、发展享受消费占比抬升，是消费升级的典型特征。")

# ===================== 4. 省域空间分布与对比 =====================
elif page == "🗺️ 省域空间分布与对比":
    st.title("🗺️ 省域空间分布与对比")
    latest_year = df["year"].max()
    st.subheader(f"横截面：{latest_year} 年各省恩格尔系数排序")
    df_latest = df[df["year"] == latest_year].copy()
    df_latest = df_latest.sort_values("engel")

    fig, ax = plt.subplots(figsize=(12, 5))
    sns.barplot(data=df_latest, x="province", y="engel", ax=ax)
    ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right")
    ax.set_title(f"{latest_year} 各省恩格尔系数")
    st.pyplot(fig)

    st.warning("提示：如果需要地图填色图，要额外准备shp地理文件 + geopandas。")

# ===================== 5. 多省份动态对比 =====================
elif page == "🎛️ 多省份动态对比":
    st.title("🎛️ 多省份动态对比面板")
    prov_all = sorted(df["province"].unique())
    selected_provs = st.multiselect("选择多个省份对比", prov_all, default=[prov_all[0]])

    if selected_provs:
        sub = df[df["province"].isin(selected_provs)]
        fig, ax = plt.subplots(figsize=(10, 5))
        for p in selected_provs:
            tmp = sub[sub["province"] == p]
            ax.plot(tmp["year"], tmp["upgrade_ratio"], marker=".", label=p)
        ax.set_title("多省份消费升级指数时序对比")
        ax.set_xlabel("年份")
        ax.set_ylabel("发展享受型消费占比")
        ax.legend()
        ax.grid(alpha=0.3)
        st.pyplot(fig)

        st.subheader("单省消费结构饼图")
        pick_p = st.selectbox("选定省份查看饼图", selected_provs)
        pick_y = st.selectbox("选定年份", sorted(df["year"].unique()))
        piece = df[(df["province"] == pick_p) & (df["year"] == pick_y)]
        if len(piece) > 0:
            vals = piece[consume_cols].iloc[0].values
            labels = ["食品烟酒", "衣着", "居住", "生活用品", "交通通信", "教育文娱", "医疗保健", "其他"]
            fig_pie, ax_pie = plt.subplots()
            ax_pie.pie(vals, labels=labels, autopct="%1.1f%%")
            ax_pie.set_title(f"{pick_p} — {pick_y} 消费结构")
            st.pyplot(fig_pie)

# ===================== 6. 消费支出相关性分析 =====================
elif page == "🔗 消费支出相关性分析":
    st.title("🔗 消费支出相关性热力图")
    corr_cols = ["food", "clothes", "reside", "daily", "traffic", "edu_culture", "health", "other"]
    corr = df[corr_cols].corr()
    fig, ax = plt.subplots(figsize=(9, 7))
    sns.heatmap(corr, annot=True, cmap="RdBu_r", ax=ax)
    ax.set_title("各类消费支出相关系数热力图")
    st.pyplot(fig)
    st.markdown("正相关代表两类消费倾向同步增加；负相关代表存在一定替代关系。")

# ===================== 7. Kmeans省份消费模式聚类 =====================
elif page == "🧩 Kmeans省份消费模式聚类":
    st.title("🧩 Kmeans 聚类：划分消费模式梯队")
    latest_year = df["year"].max()
    df_cluster = df[df["year"] == latest_year].copy()
    feature_cols = ["engel", "upgrade_ratio"]
    X = df_cluster[feature_cols]
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    k = st.slider("聚类数量 K", min_value=2, max_value=5, value=3)
    kmeans = KMeans(n_clusters=k, random_state=42, n_init="auto")
    df_cluster["cluster"] = kmeans.fit_predict(X_scaled)

    fig, ax = plt.subplots(figsize=(8, 5))
    sns.scatterplot(data=df_cluster, x="engel", y="upgrade_ratio", hue="cluster", s=80, ax=ax)
    ax.set_xlabel("恩格尔系数")
    ax.set_ylabel("消费升级占比")
    ax.set_title("省份消费模式聚类散点图")
    st.pyplot(fig)

    st.dataframe(df_cluster[["province", "engel", "upgrade_ratio", "cluster"]])
    st.info("聚类解读：不同cluster可标注为【高升级组、中等组、传统生存消费组】")

# ===================== 8. 研究结论与讨论 =====================
elif page == "📝 研究结论与讨论":
    st.title("📝 研究结论与讨论")
    st.markdown("""
    ### 主要结论
    1. 时间维度：整体上恩格尔系数持续下降，发展享受型消费占比稳步上升，全国层面消费升级趋势明显。
    2. 空间维度：省域异质性很强，发达地区消费升级指数更高，恩格尔系数更低；中西部部分省份消费结构仍偏生存型。
    3. 关联特征：不同消费类别之间存在联动关系，教育文娱、医疗保健、交通通信支出往往同向变化。
    4. 聚类结果：省份可以划分为若干消费梯队，说明消费升级不是同步推进，存在区域分化。

    ### 研究局限
    - 本分析仅使用消费支出数据，缺少居民可支配收入、物价水平等控制变量；
    - 没有构建面板回归模型识别因果关系，仅为探索性可视化分析；
    - 缺少地理矢量底图，空间可视化效果尚有提升空间。

    ### 拓展方向
    后续可以加入面板回归、空间计量模型，或者引入地理信息可视化进一步挖掘空间溢出效应。

    ### 参考文献
    [1] 国家统计局. 中国统计年鉴
    [2] 相关消费升级、居民消费结构研究文献
    """)
