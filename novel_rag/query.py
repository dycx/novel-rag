"""
查询模块
向量检索 + LLM 生成回答
"""

import sys
import time
from pathlib import Path

import requests

from .config import Config


def load_model(config: Config):
    """加载 embedding 模型"""
    from sentence_transformers import SentenceTransformer
    print(f"加载 embedding 模型: {config.embedding_model}")
    t0 = time.time()
    model = SentenceTransformer(config.embedding_model, trust_remote_code=True)
    print(f"模型加载完成 ({time.time() - t0:.1f}s)")
    return model


def get_collection(config: Config):
    """获取 ChromaDB collection"""
    import chromadb
    db_path = Path(config.db_path)
    if not db_path.exists():
        print(f"错误: 找不到向量数据库 {db_path}")
        print("请先运行索引步骤。")
        sys.exit(1)
    client = chromadb.PersistentClient(path=str(db_path))
    return client.get_collection(config.collection_name)


def retrieve(query: str, model, collection, top_k: int = 5) -> list[dict]:
    """向量检索"""
    query_embedding = model.encode([query], normalize_embeddings=True)

    results = collection.query(
        query_embeddings=query_embedding.tolist(),
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    chunks = []
    for i in range(len(results["ids"][0])):
        chunks.append({
            "id": results["ids"][0][i],
            "content": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i],
        })

    return chunks


def generate_answer(query: str, chunks: list[dict], config: Config) -> str:
    """调用 LLM 生成回答"""
    context_parts = []
    for chunk in chunks:
        meta = chunk["metadata"]
        title = meta.get("title", "未知")
        volume = meta.get("volume", "")
        header = f"【{volume} - {title}】" if volume else f"【{title}】"
        context_parts.append(f"{header}\n{chunk['content']}")

    context = "\n\n---\n\n".join(context_parts)

    prompt = f"""你是一个小说知识库助手。根据以下小说原文段落回答用户问题。

要求：
1. 只基于提供的原文段落回答，不要编造
2. 如果原文中没有相关信息，明确说明
3. 引用时标注出处（篇章和章节）

=== 原文段落 ===

{context}

=== 用户问题 ===

{query}

请基于以上原文段落回答："""

    payload = {
        "model": config.lm_studio_model,
        "messages": [
            {"role": "system", "content": f"你是小说知识库助手，基于原文段落回答关于《{config.novel_name}》的问题。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": config.llm_temperature,
        "max_tokens": config.llm_max_tokens,
    }

    try:
        resp = requests.post(config.lm_studio_url, json=payload, timeout=120)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
    except requests.exceptions.ConnectionError:
        return "错误：无法连接 LM Studio，请确认已启动并加载模型。"
    except requests.exceptions.Timeout:
        return "错误：LM Studio 响应超时（120s），模型可能负载过高。"
    except Exception as e:
        return f"错误：{e}"


def query_once(query: str, model, collection, config: Config) -> str:
    """执行一次查询"""
    print(f'\n检索: "{query}"')
    t0 = time.time()
    chunks = retrieve(query, model, collection, config.top_k)
    print(f"检索完成 ({time.time() - t0:.2f}s)，{len(chunks)} 个相关章节:\n")

    for i, chunk in enumerate(chunks):
        meta = chunk["metadata"]
        score = 1 - chunk["distance"]
        title = meta.get("title", "未知")
        volume = meta.get("volume", "")
        label = f"{volume} - {title}" if volume else title
        print(f"  {i+1}. [{score:.3f}] {label}")

    print(f"\n生成回答...")
    t0 = time.time()
    answer = generate_answer(query, chunks, config)
    print(f"完成 ({time.time() - t0:.1f}s)\n")
    print("=" * 60)
    print(answer)
    print("=" * 60)
    return answer


def run_query(config: Config, query: str = "") -> None:
    """
    执行查询
    query 为空时进入交互模式
    """
    model = load_model(config)
    collection = get_collection(config)
    print(f"数据库: {collection.count()} chunks")

    if query:
        query_once(query, model, collection, config)
    else:
        print(f"\n{'='*60}")
        print(f"  《{config.novel_name}》知识库 - 交互查询")
        print(f"  输入问题查询，输入 q/quit/exit 退出")
        print(f"{'='*60}")

        while True:
            try:
                q = input("\n请输入问题: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n再见！")
                break

            if not q:
                continue
            if q.lower() in ("q", "quit", "exit"):
                print("再见！")
                break

            query_once(q, model, collection, config)
