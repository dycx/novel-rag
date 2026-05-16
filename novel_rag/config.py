"""
配置管理
支持命令行参数、环境变量、配置文件三种方式
"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Config:
    """RAG 管道配置"""

    # === 小说信息 ===
    novel_name: str = ""                           # 小说名称（自动从文件名推断）
    input_file: str = ""                           # 输入文件路径
    output_dir: str = ""                           # 输出目录（默认: ./output/{novel_name}）
    encoding: str = ""                             # 文件编码（空=自动检测）

    # === 切块配置 ===
    chapter_pattern: str = r"^第[一二三四五六七八九十百千零\d]+章\s*.+$"
    volume_pattern: str = r"^第[一二三四五六七八九十百千零\d]+篇\s*.+$"
    max_chunk_chars: int = 5000                    # 超长章节二次分割阈值
    has_volume: bool = True                        # 是否有篇章标记

    # === Embedding 配置 ===
    embedding_model: str = "BAAI/bge-m3"
    embedding_batch_size: int = 32

    # === 向量数据库 ===
    collection_name: str = "novel_chunks"
    chroma_batch_size: int = 500

    # === LLM 配置 ===
    lm_studio_url: str = ""
    lm_studio_model: str = ""
    llm_temperature: float = 0.3
    llm_max_tokens: int = 2048
    top_k: int = 5

    # === 推导字段 ===
    chunks_path: str = field(default="", init=False)
    stats_path: str = field(default="", init=False)
    db_path: str = field(default="", init=False)

    def __post_init__(self):
        # 从环境变量填充默认值
        if not self.lm_studio_url:
            self.lm_studio_url = os.environ.get(
                "LM_STUDIO_URL", "http://127.0.0.1:1234/v1/chat/completions"
            )
        if not self.lm_studio_model:
            self.lm_studio_model = os.environ.get("LM_STUDIO_MODEL", "qwen3.5-35b-a3b")

        # 推断小说名
        if self.input_file and not self.novel_name:
            self.novel_name = Path(self.input_file).stem

        # 输出目录
        if not self.output_dir:
            self.output_dir = str(Path.cwd() / "output" / self.novel_name)

        out = Path(self.output_dir)
        self.chunks_path = str(out / "chunks.jsonl")
        self.stats_path = str(out / "chunk_stats.json")
        self.db_path = str(out / "chroma_db")

        # 从环境变量读取 embedding 配置
        self.embedding_model = os.environ.get("EMBEDDING_MODEL", self.embedding_model)

    def validate(self):
        """验证配置"""
        if not self.input_file:
            raise ValueError("必须指定 input_file（小说文件路径）")
        if not Path(self.input_file).exists():
            raise FileNotFoundError(f"找不到输入文件: {self.input_file}")

    def ensure_output_dir(self):
        """确保输出目录存在"""
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
