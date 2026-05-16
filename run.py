#!/usr/bin/env python3
"""
novel-rag: 小说 RAG 知识库构建工具

用法:
  python run.py <小说文件>                       # 运行完整流程
  python run.py <小说文件> --step chunk           # 只切块
  python run.py <小说文件> --step index            # 只索引
  python run.py <小说文件> --step index --resume   # 索引断点续传
  python run.py <小说文件> --step query            # 交互查询
  python run.py <小说文件> --step query -q "问题"  # 单次查询
  python run.py <小说文件> --step download         # 只下载模型

示例:
  python run.py ~/Downloads/雪鹰领主.txt
  python run.py ~/Downloads/雪鹰领主.txt --encoding gbk
  python run.py ~/Downloads/雪鹰领主.txt --step query -q "主角是谁"
  python run.py ~/Downloads/斗破苍穹.txt --output ./output/斗破苍穹
"""

import argparse
import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中
sys.path.insert(0, str(Path(__file__).parent))

from novel_rag.config import Config


def parse_args():
    parser = argparse.ArgumentParser(
        description="小说 RAG 知识库构建工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument("input_file", help="小说文件路径 (txt)")
    parser.add_argument("--name", help="小说名称（默认从文件名推断）")
    parser.add_argument("--output", help="输出目录（默认: ./output/{小说名}）")
    parser.add_argument("--encoding", help="文件编码（默认自动检测）")

    parser.add_argument(
        "--step",
        choices=["all", "download", "chunk", "index", "query"],
        default="all",
        help="运行步骤 (默认 all)",
    )

    # 切块参数
    g_chunk = parser.add_argument_group("切块")
    g_chunk.add_argument("--chapter-pattern", help="章节正则 (默认: 第X章 ...)")
    g_chunk.add_argument("--volume-pattern", help="篇章正则 (默认: 第X篇 ...)")
    g_chunk.add_argument("--no-volume", action="store_true", help="无篇章标记")
    g_chunk.add_argument("--max-chunk-chars", type=int, default=5000, help="超长分割阈值")

    # 索引参数
    g_index = parser.add_argument_group("索引")
    g_index.add_argument("--resume", action="store_true", help="索引断点续传")
    g_index.add_argument("--embedding-model", default="BAAI/bge-m3", help="embedding 模型")
    g_index.add_argument("--embedding-batch-size", type=int, default=32, help="embedding 批大小")

    # 查询参数
    g_query = parser.add_argument_group("查询")
    g_query.add_argument("-q", "--query", help="查询问题（不提供则交互模式）")
    g_query.add_argument("--top-k", type=int, default=5, help="返回相关章节数")
    g_query.add_argument("--lm-studio-url", help="LM Studio API 地址")
    g_query.add_argument("--lm-studio-model", help="LM Studio 模型名")

    return parser.parse_args()


def build_config(args) -> Config:
    """从命令行参数构建配置"""
    kwargs = {
        "input_file": str(Path(args.input_file).expanduser().resolve()),
        "encoding": args.encoding or "",
        "max_chunk_chars": args.max_chunk_chars,
        "has_volume": not args.no_volume,
        "embedding_model": args.embedding_model,
        "embedding_batch_size": args.embedding_batch_size,
        "top_k": args.top_k,
    }

    if args.name:
        kwargs["novel_name"] = args.name
    if args.output:
        kwargs["output_dir"] = str(Path(args.output).expanduser().resolve())
    if args.chapter_pattern:
        kwargs["chapter_pattern"] = args.chapter_pattern
    if args.volume_pattern:
        kwargs["volume_pattern"] = args.volume_pattern
    if args.lm_studio_url:
        kwargs["lm_studio_url"] = args.lm_studio_url
    if args.lm_studio_model:
        kwargs["lm_studio_model"] = args.lm_studio_model

    return Config(**kwargs)


def main():
    args = parse_args()
    config = build_config(args)
    config.validate()

    print(f"小说: {config.novel_name}")
    print(f"输入: {config.input_file}")
    print(f"输出: {config.output_dir}")
    print()

    if args.step in ("all", "download"):
        print("=" * 60)
        print("  步骤 1: 下载模型")
        print("=" * 60)
        try:
            from novel_rag.download_model import download_model
            download_model(config.embedding_model)
        except Exception as e:
            print(f"模型下载失败: {e}")
            print("请手动下载或设置 HF_ENDPOINT / HTTPS_PROXY 环境变量。")
            if args.step == "download":
                sys.exit(1)

    if args.step in ("all", "chunk"):
        print("\n" + "=" * 60)
        print("  步骤 2: 切块")
        print("=" * 60)
        from novel_rag.chunk import run_chunk
        run_chunk(config)

    if args.step in ("all", "index"):
        print("\n" + "=" * 60)
        print("  步骤 3: 索引")
        print("=" * 60)
        from novel_rag.index import run_index
        run_index(config, resume=args.resume)

    if args.step in ("all", "query"):
        print("\n" + "=" * 60)
        print("  步骤 4: 查询")
        print("=" * 60)
        from novel_rag.query import run_query
        run_query(config, query=args.query or "")


if __name__ == "__main__":
    main()
