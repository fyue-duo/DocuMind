import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.rag.retriever import retrieve
from app.rag.chat import answer


def main():
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        print('用法: python scripts/ask.py "你的问题"')
        return

    contexts = retrieve(question, top_k=5)

    print("检索到：")
    for c in contexts:
        print(f"  - {c['source']} 第 {c['page']} 页 (distance={c['distance']:.4f})")

    print("\n回答：\n")
    for token in answer(question, contexts, stream=True):
        print(token, end="", flush=True)
    print()


if __name__ == "__main__":
    main()
