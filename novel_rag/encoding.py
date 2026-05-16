"""
编码检测与转换
处理中文小说常见的 GBK/GB2312/GB18030/UTF-8 编码
"""

from pathlib import Path


def detect_encoding(file_path: str, sample_size: int = 100000) -> str:
    """
    检测文件编码
    优先尝试 UTF-8，失败后尝试 GBK/GB18030
    """
    path = Path(file_path)

    # 先尝试 UTF-8
    try:
        with open(path, "r", encoding="utf-8") as f:
            f.read(sample_size)
        return "utf-8"
    except UnicodeDecodeError:
        pass

    # 尝试 GBK
    try:
        with open(path, "r", encoding="gbk") as f:
            f.read(sample_size)
        return "gbk"
    except UnicodeDecodeError:
        pass

    # 尝试 GB18030（GBK 的超集）
    try:
        with open(path, "r", encoding="gb18030") as f:
            f.read(sample_size)
        return "gb18030"
    except UnicodeDecodeError:
        pass

    # 回退到 UTF-8 with errors='replace'
    return "utf-8"


def load_text(file_path: str, encoding: str = "") -> str:
    """
    加载文本文件
    encoding 为空时自动检测
    """
    if not encoding:
        encoding = detect_encoding(file_path)
        print(f"  编码检测: {encoding}")

    with open(file_path, "r", encoding=encoding, errors="replace") as f:
        return f.read()


def convert_to_utf8(input_path: str, output_path: str, source_encoding: str = "") -> str:
    """
    将文件转换为 UTF-8 编码
    返回检测到的源编码
    """
    if not source_encoding:
        source_encoding = detect_encoding(input_path)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    with open(input_path, "r", encoding=source_encoding, errors="replace") as f:
        text = f.read()

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)

    return source_encoding
