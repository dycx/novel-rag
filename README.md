# novel-rag

小说 RAG 知识库构建工具。输入一个小说 txt 文件，自动完成：按章节切块 → 向量索引 → 检索问答。

## 架构

```
小说.txt
  → chunk   按章节切块 → chunks.jsonl
  → index   bge-m3 embedding → ChromaDB
  → query   检索 + LLM 回答
```

**技术栈：**
- Embedding: `BAAI/bge-m3`（sentence-transformers，中文优化）
- 向量数据库: ChromaDB（本地持久化）
- LLM: LM Studio（本地推理，兼容 OpenAI API）

## 环境要求

- Python 3.11+
- macOS / Linux
- LM Studio（查询时需要，本地运行端口 1234）
- 内存 8GB+（bge-m3 模型约 1.1GB）

## 快速开始

### 1. 安装

```bash
git clone https://github.com/dycx/novel-rag.git
cd novel-rag

uv venv --python 3.11 .venv
.venv/bin/pip install -r requirements.txt
```

### 2. 准备小说文件

将小说文件转为 UTF-8 编码（如果是 GBK）：

```bash
iconv -f GBK -t UTF-8 原始文件.txt > 小说.txt
```

### 3. 一键运行

```bash
# 完整流程：下载模型 → 切块 → 索引 → 交互查询
.venv/bin/python run.py 小说.txt

# 指定编码
.venv/bin/python run.py 小说.txt --encoding gbk

# 指定输出目录
.venv/bin/python run.py 小说.txt --output ./output/我的小说
```

### 4. 分步运行

```bash
# 只切块
.venv/bin/python run.py 小说.txt --step chunk

# 只索引（需先切块）
.venv/bin/python run.py 小说.txt --step index

# 索引断点续传（中断后继续）
.venv/bin/python run.py 小说.txt --step index --resume

# 单次查询
.venv/bin/python run.py 小说.txt --step query -q "主角是谁"

# 交互查询
.venv/bin/python run.py 小说.txt --step query
```

## 输出结构

```
output/{小说名}/
├── chunks.jsonl        # 切块数据（每行一个 JSON）
├── chunk_stats.json    # 统计信息
└── chroma_db/          # ChromaDB 向量数据库
```

chunks.jsonl 格式（每行）：

```json
{
  "id": "ch_0001",
  "volume": "第一篇 龙山楼黑铁令",
  "chapter_num": "一",
  "chapter_num_arabic": 1,
  "title": "第一章 雪鹰领",
  "chapter_title": "雪鹰领",
  "content": "章节正文...",
  "char_count": 3500,
  "start_pos": 1234,
  "end_pos": 4734
}
```

## 命令行参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `input_file` | (必填) | 小说文件路径 |
| `--name` | 文件名 | 小说名称 |
| `--output` | `./output/{name}` | 输出目录 |
| `--encoding` | 自动检测 | 文件编码 |
| `--step` | `all` | 运行步骤: all/download/chunk/index/query |
| `--resume` | - | 索引断点续传 |
| `--chapter-pattern` | `^第X章\s*.+$` | 章节正则 |
| `--volume-pattern` | `^第X篇\s*.+$` | 篇章正则 |
| `--no-volume` | - | 无篇章标记的小说 |
| `--max-chunk-chars` | `5000` | 超长章节分割阈值 |
| `--embedding-model` | `BAAI/bge-m3` | embedding 模型 |
| `--embedding-batch-size` | `32` | embedding 批大小 |
| `--top-k` | `5` | 查询返回章节数 |
| `-q, --query` | - | 查询问题（不提供则交互模式） |

## 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `HF_ENDPOINT` | (空) | HuggingFace 镜像，如 `https://hf-mirror.com` |
| `LM_STUDIO_URL` | `http://127.0.0.1:1234/v1/chat/completions` | LLM API 地址 |
| `LM_STUDIO_MODEL` | `qwen3.5-35b-a3b` | LLM 模型名 |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | embedding 模型 |

## 适配不同小说

### 无篇章标记的小说

很多小说只有章节没有篇章，用 `--no-volume`：

```bash
python run.py 斗破苍穹.txt --no-volume
```

### 自定义章节格式

如果章节格式不是"第X章"：

```bash
# 匹配 "Chapter 1" 格式
python run.py novel.txt --chapter-pattern "^Chapter \d+.*$"

# 匹配纯数字章节 "1. 标题"
python run.py novel.txt --chapter-pattern "^\d+\.\s*.+$"
```

### 无章节标记的小说

如果完全没有章节标记，系统会自动按段落切分（每 3000 字一块）。

## 模型下载

首次运行会自动下载 bge-m3（约 1.1GB）。中国大陆用户建议设置镜像：

```bash
HF_ENDPOINT=https://hf-mirror.com .venv/bin/python run.py 小说.txt --step download
```

## 常见问题

**Q: 模型下载失败？**
A: 设置 `HF_ENDPOINT=https://hf-mirror.com` 或配置代理 `HTTPS_PROXY=http://127.0.0.1:1082`。

**Q: LM Studio 连接失败？**
A: 确认 LM Studio 已启动并加载模型。测试: `curl http://127.0.0.1:1234/v1/models`。

**Q: 章节切分不正确？**
A: 用 `--chapter-pattern` 自定义正则。先用 `grep -P "你的正则" 小说.txt | head` 验证匹配。

**Q: 索引中断了？**
A: 用 `--step index --resume` 断点续传。

## License

MIT
