"""
索引模块
用 sentence-transformers 生成 embedding，存入 ChromaDB
"""

import json
import sys
import time
from pathlib import Path

from .config import Config


def load_chunks(chunks_path: str) -> list[dict]:
    """加载 JSONL 切块文件"""
    chunks = []
    with open(chunks_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))
    return chunks


def run_index(config: Config, resume: bool = False) -> None:
    """
    执行索引流程
    resume=True 时跳过已索引的 chunk（断点续传）
    """
    chunks_path = Path(config.chunks_path)
    if not chunks_path.exists():
        print(f"错误: 找不到 {chunks_path}")
        print("请先运行切块步骤。")
        sys.exit(1)

    print(f"加载 embedding 模型: {config.embedding_model}")
    t0 = time.time()

    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(config.embedding_model, trust_remote_code=True)
    print(f"模型加载完成 ({time.time() - t0:.1f}s)")

    chunks = load_chunks(str(chunks_path))
    print(f"加载 {len(chunks)} 个切块")

    # ChromaDB
    import chromadb

    db_path = Path(config.db_path)
    client = chromadb.PersistentClient(path=str(db_path))

    if resume:
        try:
            collection = client.get_collection(config.collection_name)
            existing_ids = set(collection.get()["ids"])
            print(f"断点续传: 已有 {len(existing_ids)} 个 chunk")
        except Exception:
            existing_ids = set()
            collection = client.create_collection(
                name=config.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
    else:
        try:
            client.delete_collection(config.collection_name)
            print(f"已删除旧集合 '{config.collection_name}'")
        except Exception:
            pass
        existing_ids = set()
        collection = client.create_collection(
            name=config.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    # 过滤已索引的
    to_index = [c for c in chunks if c["id"] not in existing_ids]
    if not to_index:
        print("所有 chunk 已索引，无需处理。")
        return

    print(f"需要索引: {len(to_index)} / {len(chunks)} chunks")

    ids = []
    documents = []
    metadatas = []
    embeddings = []

    batch_size = config.embedding_batch_size
    total = len(to_index)
    for i in range(0, total, batch_size):
        batch = to_index[i:i + batch_size]
        texts = [c["content"] for c in batch]

        batch_embeddings = model.encode(texts, normalize_embeddings=True)

        for chunk, emb in zip(batch, batch_embeddings):
            ids.append(chunk["id"])
            documents.append(chunk["content"])
            metadatas.append({
                "volume": chunk.get("volume", ""),
                "chapter_num": chunk.get("chapter_num_arabic", 0),
                "title": chunk.get("title", ""),
                "char_count": chunk.get("char_count", 0),
            })
            embeddings.append(emb.tolist())

        done = min(i + batch_size, total)
        pct = done / total * 100
        elapsed = time.time() - t0
        eta = elapsed / done * (total - done) if done > 0 else 0
        print(f"  [{done}/{total}] {pct:.0f}% - ETA {eta:.0f}s")

    # 批量写入 ChromaDB
    print(f"\n写入 ChromaDB...")
    chroma_batch = config.chroma_batch_size
    for i in range(0, len(ids), chroma_batch):
        end = min(i + chroma_batch, len(ids))
        collection.add(
            ids=ids[i:end],
            documents=documents[i:end],
            metadatas=metadatas[i:end],
            embeddings=embeddings[i:end],
        )
        print(f"  [{end}/{len(ids)}]")

    total_time = time.time() - t0
    print(f"\n索引完成!")
    print(f"  本次索引: {len(ids)} chunks")
    print(f"  总计:     {collection.count()} chunks")
    print(f"  耗时:     {total_time:.1f}s")
    print(f"  数据库:   {db_path}")
