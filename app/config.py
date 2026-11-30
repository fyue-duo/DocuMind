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
CHROMA_DIR = os.getenv("CHROMA_DIR", "data/chroma")
COLLECTION_NAME = "documents"

# 检索 top-1 的 cosine 距离超过该值时直接拒答，不再调用大模型。
# 0.55 是在当前 20 条答案 + 10 条负样本上校准的保守值，换 embedding 模型后要重调。
REFUSAL_DISTANCE = float(os.getenv("REFUSAL_DISTANCE", "0.55"))
