"""
app.py  -  智能学术论文校对系统
Streamlit 主应用入口

运行方式：
    uv run streamlit run app.py
    或
    streamlit run app.py
"""

import os
import sys
import json
import streamlit as st
import pandas as pd
from dotenv import load_dotenv

# 路径修复（确保 src/ 可导入）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.proofreading_agent import ProofreadingAgent
from src.report_generator import to_dataframe, to_excel_bytes, to_txt_report
from src.demo_mode import run_demo, DEMO_ERRORS

# 加载 .env
load_dotenv()

# ---------------------------------------------------------------------------
# 页面配置
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="智能学术校对系统 | AcadProof",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# 自定义 CSS
# ---------------------------------------------------------------------------

st.markdown("""
<style>
/* 整体字体 */
html, body, [class*="css"] {
    font-family: "Microsoft YaHei", "PingFang SC", "Helvetica Neue", sans-serif;
}

/* 顶部 banner */
.main-title {
    background: linear-gradient(135deg, #1a3a5c 0%, #2980b9 100%);
    border-radius: 12px;
    padding: 28px 32px;
    margin-bottom: 24px;
    color: white;
    box-shadow: 0 4px 20px rgba(41,128,185,0.25);
}
.main-title h1 { font-size: 2rem; margin: 0 0 6px 0; }
.main-title p  { margin: 0; opacity: 0.85; font-size: 0.95rem; }

/* 上传卡片 */
.upload-card {
    background: #f8fbff;
    border: 2px dashed #aed6f1;
    border-radius: 10px;
    padding: 20px;
    text-align: center;
    transition: border-color 0.2s;
}
.upload-card:hover { border-color: #2980b9; }

/* 错误类型标签 */
.tag-factual      { background:#fff9c4; color:#7d6608; padding:2px 8px; border-radius:12px; font-size:0.82rem; font-weight:600; }
.tag-conceptual   { background:#fde8d8; color:#a04000; padding:2px 8px; border-radius:12px; font-size:0.82rem; font-weight:600; }
.tag-procedural   { background:#d6eaf8; color:#154360; padding:2px 8px; border-radius:12px; font-size:0.82rem; font-weight:600; }
.tag-metacognitive{ background:#d5f5e3; color:#1e5631; padding:2px 8px; border-radius:12px; font-size:0.82rem; font-weight:600; }

/* 置信度标签 */
.conf-high { background:#27ae60; color:white; padding:2px 8px; border-radius:12px; font-size:0.8rem; }
.conf-mid  { background:#f39c12; color:white; padding:2px 8px; border-radius:12px; font-size:0.8rem; }
.conf-low  { background:#e74c3c; color:white; padding:2px 8px; border-radius:12px; font-size:0.8rem; }

/* 错误卡片 */
.error-card {
    border-left: 4px solid #e74c3c;
    background: #fff5f5;
    border-radius: 0 8px 8px 0;
    padding: 14px 18px;
    margin-bottom: 12px;
}

/* 步骤条 */
.step-bar {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 10px 14px;
    background: #eaf4fb;
    border-radius: 8px;
    margin: 6px 0;
    font-size: 0.9rem;
    color: #1a5276;
}

/* 侧边栏 */
section[data-testid="stSidebar"] {
    background: #f0f4fa;
}

/* 按钮美化 */
div.stButton > button {
    background: linear-gradient(135deg, #2980b9, #1a5276);
    color: white;
    font-size: 1rem;
    font-weight: 600;
    border: none;
    border-radius: 8px;
    padding: 0.55rem 1.2rem;
    transition: all 0.2s;
    box-shadow: 0 2px 8px rgba(41,128,185,0.3);
}
div.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 14px rgba(41,128,185,0.45);
}

/* 指标卡 */
div[data-testid="metric-container"] {
    background: white;
    border: 1px solid #d6eaf8;
    border-radius: 10px;
    padding: 12px 16px;
    box-shadow: 0 1px 6px rgba(0,0,0,0.05);
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

ERROR_TYPE_LABELS = {
    "factual_error": ("事实性错误", "tag-factual"),
    "conceptual_error": ("概念性错误", "tag-conceptual"),
    "procedural_error": ("程序性错误", "tag-procedural"),
    "metacognitive_error": ("元认知错误", "tag-metacognitive"),
}

CONF_CLASS = {"高": "conf-high", "中": "conf-mid", "低": "conf-low"}


def render_error_card(idx: int, e: dict):
    """渲染单个错误卡片"""
    raw_type = e.get("错误类型", "unknown")
    label, tag_cls = ERROR_TYPE_LABELS.get(raw_type, (raw_type, "tag-factual"))
    conf = e.get("置信度", "中")
    conf_cls = CONF_CLASS.get(conf, "conf-mid")

    with st.expander(
        f"错误 #{idx}  -  {e.get('错误原文', '')[:40]}{'...' if len(e.get('错误原文',''))>40 else ''}",
        expanded=(idx == 1)
    ):
        col_meta1, col_meta2 = st.columns([2, 1])
        with col_meta1:
            st.markdown(
                f'<span class="{tag_cls}">{label}</span>',
                unsafe_allow_html=True,
            )
        with col_meta2:
            st.markdown(
                f'置信度：<span class="{conf_cls}">{conf}</span>',
                unsafe_allow_html=True,
            )

        st.markdown("---")
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**错误原文**")
            st.error(e.get("错误原文", "（未提取到）"))
            st.markdown("**错误说明**")
            st.warning(e.get("错误说明", ""))
        with col_b:
            st.markdown("**正确内容**")
            st.success(e.get("正确内容", "（参考文献中未检索到对应内容）"))
            st.markdown("**修改建议**")
            st.info(e.get("修改建议", ""))


def get_agent() -> ProofreadingAgent:
    """懒初始化 Agent（缓存到 session_state）"""
    api_key  = st.session_state.get("api_key", "")
    base_url = st.session_state.get("base_url", "")
    model    = st.session_state.get("model_name", "gpt-4o")

    cache_key = f"agent_{api_key[:8]}_{base_url}_{model}"
    if st.session_state.get("_agent_cache_key") != cache_key:
        st.session_state["_agent_cache_key"] = cache_key
        st.session_state["agent"] = ProofreadingAgent(
            openai_api_key=api_key,
            base_url=base_url or None,
            model_name=model,
        )
    return st.session_state["agent"]


# ---------------------------------------------------------------------------
# 侧边栏：API 配置
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown("## API 配置")
    st.caption("配置信息仅存在当前会话，不会被上传或保存。")

    # 从 .env 读取默认值
    default_key     = os.getenv("OPENAI_API_KEY", "")
    default_url     = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    default_model   = os.getenv("MODEL_NAME", "gpt-4o")

    api_key = st.text_input(
        "API Key",
        value=default_key,
        type="password",
        placeholder="sk-xxxxxxxxxxxxxxxxxxxx",
        help="OpenAI / OpenRouter / Kimi / DeepSeek 等兼容 OpenAI 协议的 API Key",
    )
    base_url = st.text_input(
        "API Base URL",
        value=default_url,
        placeholder="https://api.openai.com/v1",
        help="保持默认即为 OpenAI 官方；切换为其他厂商时修改此处",
    )
    model_name = st.selectbox(
        "模型",
        options=[
            "gpt-4o",
            "gpt-4-turbo",
            "gpt-4o-mini",
            "gpt-3.5-turbo",
            "moonshot-v1-32k",
            "deepseek-chat",
            "openai/gpt-4o",
        ],
        index=0,
        help="选择要调用的模型，也可手动输入其他模型名称",
    )
    custom_model = st.text_input("自定义模型名（可选）", placeholder="例如 claude-3-opus")
    if custom_model.strip():
        model_name = custom_model.strip()

    # 存入 session_state
    st.session_state["api_key"]    = api_key
    st.session_state["base_url"]   = base_url
    st.session_state["model_name"] = model_name

    st.markdown("---")
    st.markdown("### 演示模式")
    demo_mode = st.toggle(
        "使用演示数据（芍药汤案例）",
        value=False,
        help="无需 API Key，直接展示系统输出效果。基于《经典名方芍药汤的研究进展》对比 Shaoyao_Test 的预置结果。",
    )
    st.session_state["demo_mode"] = demo_mode

    st.markdown("---")
    st.markdown("### 快速配置指南")
    with st.expander("国内可用 API 推荐"):
        st.markdown("""
**OpenRouter（推荐）**
- Base URL: `https://openrouter.ai/api/v1`
- 模型: `openai/gpt-4o`
- 注册：[openrouter.ai](https://openrouter.ai)

**Kimi / Moonshot**
- Base URL: `https://api.moonshot.cn/v1`
- 模型: `moonshot-v1-32k`
- 注册：[platform.moonshot.cn](https://platform.moonshot.cn)

**DeepSeek（低成本）**
- Base URL: `https://api.deepseek.com/v1`
- 模型: `deepseek-chat`
- 注册：[platform.deepseek.com](https://platform.deepseek.com)
        """)

    st.markdown("---")
    st.markdown("### 系统说明")
    st.info("""
本系统使用 **思维链（CoT）+ RAG** 技术：

1. 上传正确参考文献 → 构建向量知识库
2. 上传待校对文档 → 提取四类知识点
3. 逐类与参考库比对 → 定位错误
4. 输出结构化报告（TXT/Excel）

支持最多 **5 份** 待校对文档批量处理。
    """)


# ---------------------------------------------------------------------------
# 主页面
# ---------------------------------------------------------------------------

st.markdown("""
<div class="main-title">
  <h1>智能学术论文校对系统</h1>
  <p>基于 LangChain · 思维链（CoT）· RAG 检索增强生成 · 四类知识分类框架</p>
</div>
""", unsafe_allow_html=True)


# Tab 布局
tab_single, tab_batch, tab_about = st.tabs(["单文档校对", "批量校对（最多5份）", "关于系统"])


# =============================================================================
# Tab 1：单文档校对
# =============================================================================

with tab_single:
    st.markdown("### 第一步：上传文档")
    col_ref, col_err = st.columns(2)

    with col_ref:
        st.markdown("""
        <div class="upload-card">
          <p><strong>正确参考文献</strong></p>
          <p style="color:#666;font-size:0.85rem">标准知识库来源，用于构建 RAG 向量索引</p>
        </div>
        """, unsafe_allow_html=True)
        correct_file = st.file_uploader(
            "上传正确参考文献（PDF / Word / TXT）",
            type=["pdf", "docx", "doc", "txt"],
            key="single_correct",
        )

    with col_err:
        st.markdown("""
        <div class="upload-card">
          <p><strong>待校对文档</strong></p>
          <p style="color:#666;font-size:0.85rem">包含潜在错误的文档，将被逐项核查</p>
        </div>
        """, unsafe_allow_html=True)
        error_file = st.file_uploader(
            "上传待校对文档（TXT / PDF / Word）",
            type=["txt", "pdf", "docx", "doc"],
            key="single_error",
        )

    st.markdown("### 第二步：启动校对")

    api_ready = bool(st.session_state.get("api_key", "").strip())
    demo_mode = st.session_state.get("demo_mode", False)

    if not api_ready and not demo_mode:
        st.warning("请在左侧边栏填写 API Key，或开启「演示模式」体验系统效果。")

    # 演示模式不需要上传文件
    run_disabled = (not demo_mode) and (not api_ready or not correct_file or not error_file)

    run_btn = st.button(
        "启动智能体校对" if not demo_mode else "加载演示数据（芍药汤案例）",
        use_container_width=True,
        disabled=run_disabled,
        key="single_run",
    )

    if run_btn and demo_mode:
        st.session_state["single_errors"]  = DEMO_ERRORS
        st.session_state["single_doc_name"] = "Shaoyao_Test.txt（演示）"
        st.success(f"演示数据加载完成！预置了 **{len(DEMO_ERRORS)}** 个芍药汤知识错误案例。")

    if run_btn and not demo_mode:
        # 进度展示
        progress_placeholder = st.empty()
        steps_placeholder    = st.empty()
        steps_log = []

        def show_progress(step, detail=""):
            steps_log.append(f"[done] {step}{(' - ' + detail) if detail else ''}")
            with steps_placeholder.container():
                for s in steps_log:
                    st.markdown(
                        f'<div class="step-bar">{s}</div>',
                        unsafe_allow_html=True,
                    )

        with st.spinner("智能体运行中，请稍候..."):
            try:
                agent = get_agent()
                # 重置文件指针
                correct_file.seek(0)
                error_file.seek(0)
                errors = agent.run(
                    correct_file=correct_file,
                    error_file=error_file,
                    progress_callback=show_progress,
                )
                st.session_state["single_errors"]  = errors
                st.session_state["single_doc_name"] = error_file.name
            except Exception as ex:
                st.error(f"校对失败：{ex}")
                st.exception(ex)
                errors = None

        if errors is not None:
            steps_placeholder.empty()
            st.success(f"校对完成！共发现 **{len(errors)}** 个潜在错误。")

    # 结果展示
    if "single_errors" in st.session_state:
        errors    = st.session_state["single_errors"]
        doc_name  = st.session_state.get("single_doc_name", "文档")

        st.markdown("---")
        st.markdown("### 第三步：查看报告")

        # 统计指标
        if errors:
            from collections import Counter
            type_counts = Counter(e.get("错误类型", "unknown") for e in errors)
            type_label_map = {
                "factual_error": "事实性",
                "conceptual_error": "概念性",
                "procedural_error": "程序性",
                "metacognitive_error": "元认知",
            }
            cols_metric = st.columns(5)
            cols_metric[0].metric("总错误数", len(errors))
            for i, (t, label) in enumerate(type_label_map.items(), 1):
                cols_metric[i].metric(f"{label}错误", type_counts.get(t, 0))

            st.markdown("---")

            # 错误卡片
            for idx, e in enumerate(errors, 1):
                render_error_card(idx, e)

            # 导出区域
            st.markdown("---")
            st.markdown("### 第四步：导出报告")
            col_dl1, col_dl2, col_dl3 = st.columns(3)

            with col_dl1:
                df = to_dataframe(errors)
                excel_bytes = to_excel_bytes(errors, doc_name)
                st.download_button(
                    "下载 Excel 报告",
                    data=excel_bytes,
                    file_name=f"{doc_name}_校对报告.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )

            with col_dl2:
                txt = to_txt_report(errors, doc_name)
                st.download_button(
                    "下载文本报告（TXT）",
                    data=txt.encode("utf-8"),
                    file_name=f"{doc_name}_校对报告.txt",
                    mime="text/plain",
                    use_container_width=True,
                )

            with col_dl3:
                csv_bytes = to_dataframe(errors).to_csv(index=False).encode("utf-8")
                st.download_button(
                    "下载 CSV 数据",
                    data=csv_bytes,
                    file_name=f"{doc_name}_校对数据.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

            # DataFrame 预览
            st.markdown("#### 报告预览（表格）")
            st.dataframe(to_dataframe(errors), use_container_width=True, height=320)

        else:
            st.info("未检测到明显错误，文档质量良好。")


# =============================================================================
# Tab 2：批量校对
# =============================================================================

with tab_batch:
    st.markdown("### 批量校对模式（最多同时处理 5 份待校对文档）")
    st.info("请先上传统一的正确参考文献，再上传多份待校对文档。所有文档共用同一参考知识库。")

    batch_correct = st.file_uploader(
        "正确参考文献（共用）",
        type=["pdf", "docx", "doc", "txt"],
        key="batch_correct",
    )

    batch_errors_files = st.file_uploader(
        "待校对文档（可多选，最多 5 份）",
        type=["txt", "pdf", "docx", "doc"],
        key="batch_errors",
        accept_multiple_files=True,
    )
    if batch_errors_files and len(batch_errors_files) > 5:
        st.warning("最多上传 5 份待校对文档，当前选择了 {} 份，将只处理前 5 份。".format(len(batch_errors_files)))
        batch_errors_files = batch_errors_files[:5]

    batch_run = st.button(
        "批量启动校对",
        use_container_width=True,
        disabled=(
            not st.session_state.get("api_key", "").strip()
            or not batch_correct
            or not batch_errors_files
        ),
        key="batch_run",
    )

    if batch_run:
        batch_results = {}
        agent = get_agent()

        # 预先加载正确文献
        with st.spinner("正在构建参考文献向量索引..."):
            batch_correct.seek(0)
            correct_docs = agent._load_document(batch_correct)
            retriever = agent._build_vector_store(correct_docs)

        progress_bar = st.progress(0)

        for file_idx, err_file in enumerate(batch_errors_files):
            st.markdown(f"**正在校对：{err_file.name}** ({file_idx+1}/{len(batch_errors_files)})")
            with st.spinner(f"处理中 {err_file.name}..."):
                try:
                    err_file.seek(0)
                    error_docs = agent._load_document(err_file)
                    error_text = "\n".join(d.page_content for d in error_docs)
                    classified = agent._classify_knowledge(error_text)
                    all_errs = []
                    type_labels = {
                        "factual": "事实性知识",
                        "conceptual": "概念性知识",
                        "procedural": "程序性知识",
                        "metacognitive": "元认知知识",
                    }
                    for ktype, label in type_labels.items():
                        items = classified.get(ktype, [])
                        if not items:
                            continue
                        query = label + ": " + "；".join(str(i) for i in items[:5])
                        retrieved = retriever.invoke(query)
                        context = "\n---\n".join(d.page_content for d in retrieved)
                        errs = agent._detect_errors(ktype, items, context)
                        all_errs.extend(errs)
                    batch_results[err_file.name] = all_errs
                    st.success(f"{err_file.name} 完成，发现 {len(all_errs)} 处错误")
                except Exception as ex:
                    batch_results[err_file.name] = []
                    st.error(f"{err_file.name} 失败：{ex}")

            progress_bar.progress((file_idx + 1) / len(batch_errors_files))

        st.session_state["batch_results"] = batch_results
        progress_bar.empty()
        st.success(f"批量校对完成！共处理 {len(batch_results)} 份文档。")

    # 批量结果展示
    if "batch_results" in st.session_state:
        results = st.session_state["batch_results"]
        st.markdown("---")
        st.markdown("### 批量校对结果")

        for doc_name, errors in results.items():
            with st.expander(f"{doc_name}  -  发现 {len(errors)} 处错误", expanded=False):
                if errors:
                    for i, e in enumerate(errors, 1):
                        render_error_card(i, e)

                    col1, col2 = st.columns(2)
                    with col1:
                        st.download_button(
                            f"下载 Excel（{doc_name}）",
                            data=to_excel_bytes(errors, doc_name),
                            file_name=f"{doc_name}_校对报告.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key=f"dl_excel_{doc_name}",
                        )
                    with col2:
                        st.download_button(
                            f"下载 TXT（{doc_name}）",
                            data=to_txt_report(errors, doc_name).encode("utf-8"),
                            file_name=f"{doc_name}_校对报告.txt",
                            mime="text/plain",
                            key=f"dl_txt_{doc_name}",
                        )
                else:
                    st.success("未检测到明显错误。")


# =============================================================================
# Tab 3：关于系统
# =============================================================================

with tab_about:
    st.markdown("""
## 关于本系统

### 项目背景
本系统依据商业计划书（bs-plan）的产品目标，面向学术论文编辑出版场景，
基于美国教育心理学家戴维·梅瑞尔的**四类知识分类理论**（事实性、概念性、程序性、元认知知识），
融合 **思维链（Chain of Thought）** 与 **RAG（检索增强生成）** 架构，
实现对学术文档的深层知识性错误检测。

### 技术栈

| 模块 | 技术选型 |
|------|----------|
| 编程语言 | Python 3.10+，uv 包管理 |
| AI 框架 | LangChain >= 0.3.0 |
| 向量数据库 | ChromaDB（内存模式） |
| 大模型接入 | OpenAI / OpenRouter / Kimi / DeepSeek（兼容 OpenAI 协议） |
| 前端框架 | Streamlit |
| 文档解析 | PyPDF / python-docx / docx2txt |
| 报告导出 | openpyxl（Excel）/ pandas |

### 工作流程

```
上传正确参考文献
       |
  构建向量索引（ChromaDB）
       |
  加载待校对文档
       |
  思维链第一步：四类知识分类提取
  +-----------------------------+
  |  事实性 / 概念性 / 程序性 / 元认知  |
  +-----------------------------+
       |
  思维链第二步：RAG 检索 + 比对
  （每类知识分别检索参考库，逐项比对）
       |
  生成结构化错误报告
  （错误原文 / 错误说明 / 正确内容 / 修改建议 / 置信度）
       |
  导出 Excel / TXT / CSV
```

### 项目结构

```
academic-proofreader/
|-- .env.example              # API Key 配置模板
|-- .gitignore
|-- pyproject.toml            # uv 项目依赖配置
|-- app.py                    # Streamlit 主应用
|-- README.md
|-- requirements.txt          # pip 备选依赖
|-- DEPLOY.md                 # 部署指南
+-- src/
    |-- __init__.py
    |-- proofreading_agent.py # 智能体核心引擎
    |-- report_generator.py   # 报告生成（Excel / TXT）
    +-- demo_mode.py          # 演示模式（无需 API Key）
```

### 安全设计（依据 OWASP LLM Top 10 2025）
- **提示注入防护**：严格指令边界，系统提示优先级保障
- **知识库投毒防护**：仅接受用户上传，置信度评分降权异常检索
- **数据隐私保护**：API Key 仅存当前会话，不持久化；文件处理后立即清理
- **输出过滤**：JsonOutputParser 结构化约束，防止不当输出

### 开发者
李晗语 - 出版学 - 2026 年 AI 产品课
    """)

    st.markdown("---")
    st.markdown("### 快速启动（本地开发）")
    st.code("""
# 1. 克隆仓库
git clone https://github.com/your-username/academic-proofreader.git
cd academic-proofreader

# 2. 安装 uv（如尚未安装）
pip install uv

# 3. 安装依赖
uv sync

# 4. 配置 API Key
cp .env.example .env
# 编辑 .env 填写 OPENAI_API_KEY

# 5. 启动
uv run streamlit run app.py
    """, language="bash")
