import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url=os.getenv("DASHSCOPE_BASE_URL"),
)

resp = client.chat.completions.create(
    model=os.getenv("CHAT_MODEL", "deepseek-v3"),
    messages=[{"role": "user", "content": "用一句话介绍你自己"}],
)
print("chat:", resp.choices[0].message.content)

emb = client.embeddings.create(
    model=os.getenv("EMBED_MODEL", "text-embedding-v3"),
    input=["红豆日记是一个本地日记小程序"],
)
print("embedding dimension:", len(emb.data[0].embedding))
