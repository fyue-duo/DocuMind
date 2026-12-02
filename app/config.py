import os

from dotenv import load_dotenv

load_dotenv()

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
DASHSCOPE_BASE_URL = os.getenv(
    "DASHSCOPE_BASE_URL",
    "https://dashscope.aliyuncs.com/compatible-mode/v1",
)
CHAT_MODEL = os.getenv("CHAT_MODEL", "deepseek-v4.1-flash")
EMBED_MODEL = os.getenv("EMBED_MODEL", "qwen3.7-text-embedding")
# 答案评测用的模型；留空则复用 CHAT_MODEL
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "") or CHAT_MODEL
# 生成温度；评测需要可复现，默认 0
TEMPERATURE = float(os.getenv("TEMPERATURE", "0"))
CHROMA_DIR = os.getenv("CHROMA_DIR", "data/chroma")
COLLECTION_NAME = "documents"

# 检索 top-1 的 cosine 距离超过该值时直接拒答，不再调用大模型。
# 0.55 是在当前 20 条答案 + 10 条负样本上校准的保守值，换 embedding 模型后要重调。
REFUSAL_DISTANCE = float(os.getenv("REFUSAL_DISTANCE", "0.55"))

# vector：纯向量检索；hybrid：BM25 + 向量，加权 RRF 融合
RETRIEVAL_MODE = os.getenv("RETRIEVAL_MODE", "hybrid").lower()

# 安全相关：留空 API_TOKEN 表示本地 demo 不启用鉴权
API_TOKEN = os.getenv("API_TOKEN", "")

_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:8000,http://127.0.0.1:8000",
)
ALLOWED_ORIGINS = [item.strip() for item in _origins.split(",") if item.strip()]

# 每个 IP 每分钟最多请求数；0 表示关闭
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))

# 文档解析上限，避免畸形 PDF / 超大文本拖垮服务
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "300"))
MAX_DOC_CHARS = int(os.getenv("MAX_DOC_CHARS", "500000"))

# 上游模型调用超时与重试
API_TIMEOUT_SECONDS = float(os.getenv("API_TIMEOUT_SECONDS", "60"))
API_MAX_RETRIES = int(os.getenv("API_MAX_RETRIES", "2"))

# 检索后重排：默认关闭。A/B 显示 MRR 略升，但答案正确率下降。
RERANK_ENABLED = os.getenv("RERANK_ENABLED", "false").lower() == "true"
RERANK_MODEL = os.getenv("RERANK_MODEL", "gte-rerank-v2")
RERANK_ENDPOINT = os.getenv(
    "RERANK_ENDPOINT",
    "https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank",
)
# 只重排已召回的 top-k，避免 rerank 把答案挤出候选集
RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "5"))
RERANK_TIMEOUT_SECONDS = float(os.getenv("RERANK_TIMEOUT_SECONDS", "15"))

# 入库任务持久化
JOBS_DB = os.getenv("JOBS_DB", "data/jobs.db")

# 流式请求尽量带上 usage（部分兼容接口不支持，会自动降级）
STREAM_INCLUDE_USAGE = (
    os.getenv("STREAM_INCLUDE_USAGE", "true").lower() == "true"
)

# 成本单价（每百万 token，元）；默认 0 表示只统计 token，不算钱
PRICE_INPUT_PER_M = float(os.getenv("PRICE_INPUT_PER_M", "0"))
PRICE_OUTPUT_PER_M = float(os.getenv("PRICE_OUTPUT_PER_M", "0"))
PRICE_EMBED_PER_M = float(os.getenv("PRICE_EMBED_PER_M", "0"))
PRICE_RERANK_PER_M = float(os.getenv("PRICE_RERANK_PER_M", "0"))
