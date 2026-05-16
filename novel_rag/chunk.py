"""
小说切块模块
按章节切分，保留元数据（篇章、章节号、标题）
支持自定义正则模式，适配不同小说格式
"""

import json
import re
from pathlib import Path

from .config import Config
from .encoding import load_text


def split_into_chapters(text: str, config: Config) -> list[dict]:
    """
    按章节切分小说
    返回 chunk 列表，每个 chunk 包含 content + metadata
    """
    chapter_pattern = re.compile(config.chapter_pattern, re.MULTILINE)

    chapters = [(m.start(), m.group().strip()) for m in chapter_pattern.finditer(text)]
    print(f"  章节匹配: {len(chapters)} 个")

    if not chapters:
        print("  警告: 未匹配到任何章节，回退到按段落切分")
        return split_by_paragraphs(text, config)

    # 构建篇章映射
    volume_map = {}
    if config.has_volume:
        volume_pattern = re.compile(config.volume_pattern, re.MULTILINE)
        volumes = [(m.start(), m.group().strip()) for m in volume_pattern.finditer(text)]
        print(f"  篇章匹配: {len(volumes)} 个")

        vol_idx = 0
        for pos, _ in chapters:
            while vol_idx < len(volumes) - 1 and volumes[vol_idx + 1][0] < pos:
                vol_idx += 1
            if vol_idx < len(volumes):
                volume_map[pos] = volumes[vol_idx][1]

    # 按章节切分
    chunks = []
    for i, (start, title) in enumerate(chapters):
        end = chapters[i + 1][0] if i + 1 < len(chapters) else len(text)
        content = text[start:end].strip()

        # 提取章节号
        ch_num_match = re.match(r"第([一二三四五六七八九十百千零\d]+)章", title)
        ch_num = ch_num_match.group(1) if ch_num_match else str(i + 1)

        # 章节标题（去掉"第X章"前缀）
        ch_title = re.sub(r"^第[一二三四五六七八九十百千零\d]+章\s*", "", title)

        chunk = {
            "id": f"ch_{i+1:04d}",
            "volume": volume_map.get(start, ""),
            "chapter_num": ch_num,
            "chapter_num_arabic": i + 1,
            "title": title,
            "chapter_title": ch_title,
            "content": content,
            "char_count": len(content),
            "start_pos": start,
            "end_pos": end,
        }
        chunks.append(chunk)

    return chunks


def split_by_paragraphs(text: str, config: Config, chars_per_chunk: int = 3000) -> list[dict]:
    """
    无章节标记时按段落切分（回退方案）
    """
    paragraphs = re.split(r"\n\s*\n", text)
    chunks = []
    current = ""
    chunk_idx = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current) + len(para) > chars_per_chunk and current:
            chunk_idx += 1
            chunks.append({
                "id": f"p_{chunk_idx:04d}",
                "volume": "",
                "chapter_num": str(chunk_idx),
                "chapter_num_arabic": chunk_idx,
                "title": f"段落 {chunk_idx}",
                "chapter_title": f"段落 {chunk_idx}",
                "content": current.strip(),
                "char_count": len(current.strip()),
                "start_pos": 0,
                "end_pos": 0,
            })
            current = para
        else:
            current += "\n\n" + para if current else para

    if current.strip():
        chunk_idx += 1
        chunks.append({
            "id": f"p_{chunk_idx:04d}",
            "volume": "",
            "chapter_num": str(chunk_idx),
            "chapter_num_arabic": chunk_idx,
            "title": f"段落 {chunk_idx}",
            "chapter_title": f"段落 {chunk_idx}",
            "content": current.strip(),
            "char_count": len(current.strip()),
            "start_pos": 0,
            "end_pos": 0,
        })

    return chunks


def split_long_chunks(chunks: list[dict], max_chars: int = 5000) -> list[dict]:
    """
    超长 chunk 按段落进一步细分
    """
    result = []
    for chunk in chunks:
        if chunk["char_count"] <= max_chars:
            result.append(chunk)
        else:
            paragraphs = re.split(r"\n\s*\n", chunk["content"])
            current = ""
            part_idx = 1

            for para in paragraphs:
                if len(current) + len(para) > max_chars and current:
                    sub = chunk.copy()
                    sub["id"] = f"{chunk['id']}_p{part_idx}"
                    sub["content"] = current.strip()
                    sub["char_count"] = len(current.strip())
                    sub["title"] = f"{chunk['title']} (第{part_idx}部分)"
                    result.append(sub)
                    part_idx += 1
                    current = para
                else:
                    current += "\n\n" + para if current else para

            if current.strip():
                sub = chunk.copy()
                sub["id"] = f"{chunk['id']}_p{part_idx}"
                sub["content"] = current.strip()
                sub["char_count"] = len(current.strip())
                if part_idx > 1:
                    sub["title"] = f"{chunk['title']} (第{part_idx}部分)"
                result.append(sub)

    return result


def run_chunk(config: Config) -> list[dict]:
    """
    执行完整切块流程
    返回 chunk 列表
    """
    config.ensure_output_dir()

    print(f"加载小说: {config.input_file}")
    text = load_text(config.input_file, config.encoding)
    print(f"  总字数: {len(text)}")

    print(f"\n切分章节...")
    chunks = split_into_chapters(text, config)
    print(f"  章节数: {len(chunks)}")

    print(f"\n细分超长章节 (>{config.max_chunk_chars} 字)...")
    chunks = split_long_chunks(chunks, config.max_chunk_chars)
    print(f"  切块数: {len(chunks)}")

    # 统计
    char_counts = [c["char_count"] for c in chunks]
    stats = {
        "novel_name": config.novel_name,
        "total_chunks": len(chunks),
        "total_chars": sum(char_counts),
        "avg_chars": sum(char_counts) // len(chunks),
        "min_chars": min(char_counts),
        "max_chars": max(char_counts),
        "volumes": len(set(c["volume"] for c in chunks if c["volume"])),
    }

    # 写入 JSONL
    chunks_path = Path(config.chunks_path)
    with open(chunks_path, "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    # 写入统计
    stats_path = Path(config.stats_path)
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print(f"\n切块结果:")
    print(f"  总切块: {stats['total_chunks']}")
    print(f"  总字数: {stats['total_chars']}")
    print(f"  平均字数/块: {stats['avg_chars']}")
    print(f"  最小/最大: {stats['min_chars']} / {stats['max_chars']}")
    if stats["volumes"]:
        print(f"  篇章数: {stats['volumes']}")
    print(f"  输出: {chunks_path}")

    return chunks
