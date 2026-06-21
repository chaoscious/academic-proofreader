# 🔬 智能学术论文校对系统 (AcadProof)

> 基于 **LangChain + 思维链（CoT）+ RAG** 的学术论文深层知识性错误检测工具

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![LangChain](https://img.shields.io/badge/LangChain-0.3%2B-green?logo=chainlink)](https://langchain.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.40%2B-red?logo=streamlit)](https://streamlit.io)
[![uv](https://img.shields.io/badge/uv-package%20manager-orange)](https://github.com/astral-sh/uv)

---

## ✨ 功能特性

- 📄 **多格式文档支持**：PDF / Word (.docx) / TXT 
- 🧠 **四类知识分类**：事实性 · 概念性 · 程序性 · 元认知知识
- 🔍 **RAG 精准检索**：基于 ChromaDB 向量索引，按知识类型分别检索参考文献
- ⛓️ **思维链推理**：CoT 逐步引导大模型完成分类→检索→比对的完整推理链
- 📊 **结构化输出**：Excel 彩色报告 + TXT 文本报告 + CSV 原始数据
- 🔄 **批量处理**：支持同时上传最多 5 份待校对文档
- 🔐 **多平台兼容**：支持 OpenAI / OpenRouter / Kimi / DeepSeek

---

## 🚀 快速启动

### 前置条件

- Python ≥ 3.10
- [uv](https://github.com/astral-sh/uv) 包管理器

### 安装 uv（如尚未安装）

```bash
pip install uv
```

### 克隆并启动

```bash
# 1. 克隆仓库
git clone https://github.com/your-username/academic-proofreader.git
cd academic-proofreader

# 2. 安装所有依赖
uv sync

# 3. 配置 API Key
cp .env.example .env
# 使用文本编辑器编辑 .env，填写 OPENAI_API_KEY

# 4. 启动 Web 应用
uv run streamlit run app.py
```

浏览器访问 **http://localhost:8501** 即可使用。

---

## 🔑 API Key 获取

| 服务商 | 注册地址 | 特点 |
|--------|---------|------|
| OpenAI 官方 | [platform.openai.com](https://platform.openai.com) | 官方，功能最完整 |
| **OpenRouter（推荐）** | [openrouter.ai](https://openrouter.ai) | 聚合多模型，国内可访问 |
| Kimi / Moonshot | [platform.moonshot.cn](https://platform.moonshot.cn) | 国内稳定，中文优化 |
| DeepSeek | [platform.deepseek.com](https://platform.deepseek.com) | 国内低成本 |

---

## 📁 项目结构

```
academic-proofreader/
├── .env.example              # API Key 配置模板（复制为 .env 使用）
├── .gitignore                # Git 忽略规则
├── pyproject.toml            # uv 项目依赖配置
├── app.py                    # Streamlit 主应用入口
├── README.md
└── src/
    ├── __init__.py
    ├── proofreading_agent.py # 智能体核心引擎（RAG + CoT）
    └── report_generator.py  # 报告生成模块（Excel / TXT / CSV）
```

---

## 🧠 工作原理

```
用户上传正确参考文献
        ↓
  文档加载 → 文本切块 → 构建 ChromaDB 向量索引
        ↓
用户上传待校对文档
        ↓
  思维链第一步：四类知识提取（CoT）
  ┌──────────────────────────────────────┐
  │  事实性知识（人名/数据/术语）           │
  │  概念性知识（概念关系/因果逻辑）         │
  │  程序性知识（实验方法/技术参数）         │
  │  元认知知识（研究路径/方法论判断）       │
  └──────────────────────────────────────┘
        ↓
  思维链第二步：分类 RAG 检索 + 比对
  （每类知识分别检索参考库，逐项与参考内容对比）
        ↓
  生成结构化错误报告
  ├── 错误原文
  ├── 错误类型（事实/概念/程序/元认知）
  ├── 错误说明
  ├── 正确内容
  ├── 修改建议
  └── 置信度（高/中/低）
        ↓
  导出 Excel / TXT / CSV
```

---

## ⚙️ 配置说明

编辑 `.env` 文件：

```env
# OpenAI 官方
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o

# 或使用 OpenRouter（国内可用，支持多模型）
# OPENAI_API_KEY=sk-or-xxxxxxxxxxxx
# OPENAI_BASE_URL=https://openrouter.ai/api/v1
# MODEL_NAME=openai/gpt-4o
```

---

## 🔐 安全设计

依据 **OWASP LLM 安全 Top 10（2025）** 设计：

- **提示注入防护**（LLM01）：严格系统指令边界，JsonOutputParser 结构化约束
- **知识库投毒防护**（LLM04）：置信度评分，检索结果可信度过滤
- **数据隐私保护**（LLM02）：API Key 仅存 Session，文件处理后立即删除临时文件
- **输出安全**（LLM05）：结构化 JSON 输出解析，拦截不当内容

---

## 📊 输出示例

### Excel 报告

彩色分类表格，包含：序号 · 错误类型 · 错误原文 · 错误说明 · 正确内容 · 修改建议 · 置信度

### TXT 报告（negative.txt 格式）

```
智能学术校对报告
校对文档：Shaoyao_Test.txt
生成时间：2026-06-21 12:00:00
共发现错误：14 处
============================================================

一、事实性错误（Factual Errors）
指涉及具体数据、人名、数量等可直接验证的事实性信息被篡改。

错误1：全方含有黄芩、黄连、白芍...
...
```

---

## 🛠️ 开发 & 贡献

```bash
# 进入虚拟环境
uv venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 添加新依赖
uv add <package-name>

# 运行应用（开发模式）
uv run streamlit run app.py --server.runOnSave=true
```

---

## 📄 许可证

MIT License · 2026 · 李晗语
