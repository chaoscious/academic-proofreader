# 🚀 部署指南

本项目支持多种部署方式：本地运行、Streamlit Cloud（免费）、Docker 容器。

---

## 方案一：本地运行（推荐开发时使用）

```bash
# 1. 克隆项目
git clone https://github.com/your-username/academic-proofreader.git
cd academic-proofreader

# 2. 安装依赖（选其一）
# 方案A：uv（推荐）
pip install uv
uv sync

# 方案B：pip
pip install -r requirements.txt

# 3. 配置 API Key
cp .env.example .env
# 编辑 .env 填写 OPENAI_API_KEY

# 4. 启动
uv run streamlit run app.py
# 或
streamlit run app.py
```

访问：http://localhost:8501

---

## 方案二：Streamlit Cloud（免费公网部署）

> Streamlit Cloud 可将 GitHub 仓库直接部署为公开网页，无需服务器。

**步骤：**

1. **将代码 Push 到 GitHub**

```bash
git init
git add .
git commit -m "feat: 初始化智能学术校对系统"
git remote add origin https://github.com/your-username/academic-proofreader.git
git push -u origin main
```

2. **注册 Streamlit Cloud**
   - 访问 [share.streamlit.io](https://share.streamlit.io)
   - 用 GitHub 账号登录

3. **创建新应用**
   - New app → 选择仓库 → 主文件选 `app.py` → Deploy

4. **配置 Secrets（替代 .env）**
   - 在 Streamlit Cloud 控制台：Settings → Secrets
   - 粘贴以下内容（修改为真实值）：
   ```toml
   OPENAI_API_KEY = "sk-xxxxxxxxxxxx"
   OPENAI_BASE_URL = "https://api.openai.com/v1"
   MODEL_NAME = "gpt-4o"
   ```

5. 部署完成后获得公开 URL，例如：
   `https://your-username-academic-proofreader-app-xxxxx.streamlit.app`

---

## 方案三：Docker 部署

```dockerfile
# Dockerfile（自行创建）
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

```bash
docker build -t academic-proofreader .
docker run -p 8501:8501 \
  -e OPENAI_API_KEY=sk-xxx \
  -e OPENAI_BASE_URL=https://api.openai.com/v1 \
  -e MODEL_NAME=gpt-4o \
  academic-proofreader
```

---

## 方案四：GitHub Actions 自动部署

本项目已包含 `.github/workflows/ci.yml`，每次 push 到 main 分支时自动：
- 检查代码语法
- 安装依赖测试
- 验证核心模块导入

如需自动部署到 Streamlit Cloud，在 CI 中添加 webhook 触发即可。

---

## 常见问题

| 问题 | 解决方案 |
|------|---------|
| `ModuleNotFoundError: langchain_chroma` | 运行 `pip install langchain-chroma` |
| API 连接超时 | 检查 `OPENAI_BASE_URL` 是否正确，国内建议使用 OpenRouter |
| 上传 PDF 失败 | 确认 PDF 不是扫描件（纯图片 PDF 需 OCR，暂不支持） |
| chromadb 内存不足 | 减小 `chunk_size`（在 `proofreading_agent.py` 中调整） |
| Streamlit Cloud 免费版超时 | 使用更小的模型如 `gpt-4o-mini` 或 `deepseek-chat` |
