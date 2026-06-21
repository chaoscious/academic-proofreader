"""
proofreading_agent.py
智能校对核心引擎：加载文档 → RAG 向量检索 → 思维链（CoT）四类知识分类 → 逐项比对错误
"""

import os
import json
import tempfile
import logging
from typing import List, Dict, Any, Optional

# 延迟导入 langchain 相关模块，避免在演示模式下因缺少依赖而崩溃
ChatOpenAI = None
OpenAIEmbeddings = None
PyPDFLoader = None
Docx2txtLoader = None
TextLoader = None
RecursiveCharacterTextSplitter = None
Chroma = None
ChatPromptTemplate = None
JsonOutputParser = None
StrOutputParser = None

def _ensure_langchain():
    """在实际需要使用 langchain 时才导入，缺失则抛出友好错误"""
    global ChatOpenAI, OpenAIEmbeddings, PyPDFLoader, Docx2txtLoader
    global TextLoader, RecursiveCharacterTextSplitter, Chroma
    global ChatPromptTemplate, JsonOutputParser, StrOutputParser

    if ChatOpenAI is not None:
        return

    missing = []
    try:
        from langchain_openai import ChatOpenAI as _C, OpenAIEmbeddings as _E
        ChatOpenAI = _C
        OpenAIEmbeddings = _E
    except ImportError:
        missing.append("langchain-openai")
    try:
        from langchain_community.document_loaders import PyPDFLoader as _P, Docx2txtLoader as _D, TextLoader as _T
        PyPDFLoader = _P
        Docx2txtLoader = _D
        TextLoader = _T
    except ImportError:
        missing.append("langchain-community")
    try:
        from langchain.text_splitter import RecursiveCharacterTextSplitter as _R
        RecursiveCharacterTextSplitter = _R
    except ImportError:
        missing.append("langchain")
    try:
        from langchain_chroma import Chroma as _Ch
        Chroma = _Ch
    except ImportError:
        missing.append("langchain-chroma")
    try:
        from langchain_core.prompts import ChatPromptTemplate as _CP
        from langchain_core.output_parsers import JsonOutputParser as _JP, StrOutputParser as _SP
        ChatPromptTemplate = _CP
        JsonOutputParser = _JP
        StrOutputParser = _SP
    except ImportError:
        missing.append("langchain-core")

    if missing:
        raise ImportError(
            f"缺少以下依赖包: {', '.join(missing)}\n"
            f"请在终端执行:\n"
            f"  pip install {' '.join(missing)}\n"
            f"或一次性安装全部:\n"
            f"  pip install -r requirements.txt"
        )

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# 提示词模板（中文学术场景，强调四类知识分类 + 思维链）
# ─────────────────────────────────────────────────────────────────────────────

CLASSIFY_PROMPT = """\
你是一名严谨的学术期刊编辑，请将以下文本按照四类知识框架进行分类并提取关键事实。

四类知识定义：
- factual（事实性知识）：具体的术语、人名、机构名、数据数字、日期、地点、信息来源等可直接验证的内容
- conceptual（概念性知识）：概念间的关系、理论框架、因果逻辑、分类体系
- procedural（程序性知识）：算法、公式、研究方法、实验流程、技术标准、操作参数
- metacognitive（元认知知识）：研究路径判断、方法论选择、研究现状评估、自我监控认知

待分类文本：
{text}

输出严格的 JSON 格式（不要有任何额外文字）：
{{
  "factual": ["提取出的事实项1", "提取出的事实项2", ...],
  "conceptual": ["概念关系1", "概念关系2", ...],
  "procedural": ["程序知识1", "程序知识2", ...],
  "metacognitive": ["元认知判断1", "元认知判断2", ...]
}}
"""

DETECT_ERRORS_PROMPT = """\
你是一位专业的学术校对专家，擅长发现学术论文中的知识性错误。

当前任务：对比「待校对项」与「参考知识库内容」，找出所有不一致或错误之处。

知识类型：{knowledge_type}
知识类型说明：{knowledge_type_desc}

待校对的知识项（来自待校对文档）：
{items}

从参考文献知识库中检索到的相关内容：
{context}

请逐一分析每个待校对项：
1. 与参考知识库进行对比
2. 判断是否存在错误（数据错误、人名错误、概念颠倒、逻辑错误、方法替换等）
3. 给出错误的原始文本、正确内容、修改建议和置信度

输出严格的 JSON 列表（如无错误则返回空列表 []）：
[
  {{
    "错误原文": "原文中的错误表述",
    "错误类型": "factual_error 或 conceptual_error 或 procedural_error 或 metacognitive_error",
    "错误说明": "详细说明为何这是错误",
    "正确内容": "基于参考文献的正确表述",
    "修改建议": "如何改写这段内容",
    "置信度": "高 或 中 或 低"
  }}
]
"""

KNOWLEDGE_TYPE_DESC = {
    "factual": "事实性知识：人名、数据、术语、日期等可验证事实",
    "conceptual": "概念性知识：概念间关系、因果逻辑、配伍关系、理论框架",
    "procedural": "程序性知识：实验方法、分析技术、筛选标准、操作流程",
    "metacognitive": "元认知知识：研究路径、研究现状判断、方法论认知"
}


# ─────────────────────────────────────────────────────────────────────────────
# 核心 Agent 类
# ─────────────────────────────────────────────────────────────────────────────

class ProofreadingAgent:
    """
    智能学术校对 Agent。
    
    使用流程：
        agent = ProofreadingAgent(api_key=..., base_url=..., model_name=...)
        errors = agent.run(correct_file_obj, error_file_obj)
    """

    def __init__(
        self,
        openai_api_key: str,
        base_url: Optional[str] = None,
        model_name: str = "gpt-4o",
        chunk_size: int = 800,
        chunk_overlap: int = 150,
        top_k: int = 5,
    ):
        _ensure_langchain()
        self.llm = ChatOpenAI(
            model=model_name,
            temperature=0.0,
            openai_api_key=openai_api_key,
            openai_api_base=base_url if base_url else None,
            timeout=120,
        )
        self.embeddings = OpenAIEmbeddings(
            openai_api_key=openai_api_key,
            openai_api_base=base_url if base_url else None,
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", "。", "；", ".", ",", " "],
        )
        self.top_k = top_k

    # ------------------------------------------------------------------
    # 文档加载
    # ------------------------------------------------------------------

    def _load_document(self, file_obj) -> List:
        """根据文件扩展名自动加载文档（支持 PDF / DOCX / TXT）"""
        name = getattr(file_obj, "name", "unknown.txt")
        suffix = name.rsplit(".", 1)[-1].lower()

        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{suffix}") as tmp:
            tmp.write(file_obj.read() if hasattr(file_obj, "read") else file_obj.getvalue())
            tmp_path = tmp.name

        try:
            if suffix == "pdf":
                loader = PyPDFLoader(tmp_path)
            elif suffix in ("docx", "doc"):
                loader = Docx2txtLoader(tmp_path)
            else:
                loader = TextLoader(tmp_path, encoding="utf-8")
            docs = loader.load()
        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

        return docs

    # ------------------------------------------------------------------
    # 向量索引构建
    # ------------------------------------------------------------------

    def _build_vector_store(self, correct_docs):
        """将正确文档切块并构建内存向量检索器"""
        chunks = self.text_splitter.split_documents(correct_docs)
        vectorstore = Chroma.from_documents(
            documents=chunks,
            embedding=self.embeddings,
        )
        return vectorstore.as_retriever(search_kwargs={"k": self.top_k})

    # ------------------------------------------------------------------
    # 思维链第一步：四类知识提取
    # ------------------------------------------------------------------

    def _classify_knowledge(self, text: str) -> Dict[str, List[str]]:
        """对待校对文本按四类知识框架进行分类"""
        prompt = ChatPromptTemplate.from_template(CLASSIFY_PROMPT)
        chain = prompt | self.llm | JsonOutputParser()
        try:
            result = chain.invoke({"text": text[:6000]})  # 防止超长 context
            # 确保四个字段存在
            for k in ("factual", "conceptual", "procedural", "metacognitive"):
                result.setdefault(k, [])
            return result
        except Exception as e:
            logger.warning(f"知识分类失败：{e}")
            return {"factual": [], "conceptual": [], "procedural": [], "metacognitive": []}

    # ------------------------------------------------------------------
    # 思维链第二步：逐类比对检测错误
    # ------------------------------------------------------------------

    def _detect_errors(
        self,
        knowledge_type: str,
        items: List[str],
        context: str
    ) -> List[Dict]:
        """将某类知识项与检索到的参考上下文进行比对，返回错误列表"""
        if not items:
            return []

        prompt = ChatPromptTemplate.from_template(DETECT_ERRORS_PROMPT)
        chain = prompt | self.llm | JsonOutputParser()

        try:
            result = chain.invoke({
                "knowledge_type": knowledge_type,
                "knowledge_type_desc": KNOWLEDGE_TYPE_DESC.get(knowledge_type, ""),
                "items": json.dumps(items, ensure_ascii=False, indent=2),
                "context": context[:4000],
            })
            if isinstance(result, list):
                return result
            elif isinstance(result, dict):
                return [result]
            return []
        except Exception as e:
            logger.warning(f"{knowledge_type} 错误检测失败：{e}")
            return []

    # ------------------------------------------------------------------
    # 主入口
    # ------------------------------------------------------------------

    def run(
        self,
        correct_file,
        error_file,
        progress_callback=None
    ) -> List[Dict]:
        """
        完整校对流程：加载 → 向量索引 → 知识分类 → 逐项比对 → 返回错误列表
        
        Args:
            correct_file: 正确参考文献文件对象（Streamlit UploadedFile 或 file-like）
            error_file: 待校对文档文件对象
            progress_callback: 可选，接受 (step: str, detail: str) 的进度回调
        
        Returns:
            错误字典列表
        """

        def _cb(step, detail=""):
            if progress_callback:
                progress_callback(step, detail)

        _cb("正在加载参考文献并构建向量索引…")
        correct_docs = self._load_document(correct_file)
        retriever = self._build_vector_store(correct_docs)

        _cb("正在加载待校对文档…")
        error_docs = self._load_document(error_file)
        error_text = "\n".join(d.page_content for d in error_docs)

        _cb("思维链第一步：按四类知识框架提取关键项…")
        classified = self._classify_knowledge(error_text)

        all_errors: List[Dict] = []
        type_labels = {
            "factual": "事实性知识",
            "conceptual": "概念性知识",
            "procedural": "程序性知识",
            "metacognitive": "元认知知识",
        }

        for ktype, label in type_labels.items():
            items = classified.get(ktype, [])
            if not items:
                _cb(f"思维链比对：{label}（无提取项，跳过）")
                continue

            _cb(f"思维链第二步：比对 {label}（{len(items)} 项）…")

            # 构造检索查询
            query = f"{label}: " + "；".join(str(i) for i in items[:5])
            retrieved_docs = retriever.invoke(query)
            context = "\n---\n".join(d.page_content for d in retrieved_docs)

            errors = self._detect_errors(ktype, items, context)
            all_errors.extend(errors)
            _cb(f"{label} 完成，发现 {len(errors)} 个潜在错误")

        _cb("校对完成", f"共发现 {len(all_errors)} 个潜在错误")
        return all_errors
