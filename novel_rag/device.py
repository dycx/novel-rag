"""
设备检测工具
处理 macOS MPS / CUDA / CPU 设备兼容性
"""

import sys


def detect_device() -> str:
    """
    检测最佳推理设备
    macOS Apple Silicon: 优先 MPS，不支持时回退 CPU
    其他平台: 有 CUDA 用 CUDA，否则 CPU
    """
    try:
        import torch

        # CUDA（Linux/Windows + NVIDIA GPU）
        if torch.cuda.is_available():
            return "cuda"

        # MPS（macOS Apple Silicon）
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            # 验证 MPS 是否真的可用（某些 PyTorch 版本会误报）
            try:
                t = torch.zeros(1, device="mps")
                del t
                return "mps"
            except Exception:
                print("  MPS 检测通过但实际不可用，回退到 CPU")
                return "cpu"

        return "cpu"
    except ImportError:
        return "cpu"


def load_model_safe(model_name: str, trust_remote_code: bool = True):
    """
    安全加载 embedding 模型
    自动处理 MPS 兼容性问题（macOS Apple Silicon 常见）

    返回: (model, device_str)
    """
    from sentence_transformers import SentenceTransformer

    device = detect_device()
    print(f"  检测设备: {device}")

    # macOS MPS 需要特殊处理
    if device == "mps":
        try:
            # 先尝试 MPS
            model = SentenceTransformer(
                model_name,
                device="mps",
                trust_remote_code=trust_remote_code,
            )
            # 验证模型能在 MPS 上运行
            model.encode(["测试"], show_progress_bar=False)
            print(f"  MPS 加载成功")
            return model, "mps"
        except Exception as e:
            err_msg = str(e)
            print(f"  MPS 加载失败: {err_msg[:100]}")
            print(f"  回退到 CPU（速度较慢但稳定）")

    # CPU 或 CUDA
    if device == "cuda":
        print(f"  使用 CUDA")

    model = SentenceTransformer(
        model_name,
        device="cpu" if device == "mps" else device,
        trust_remote_code=trust_remote_code,
    )
    return model, "cpu" if device == "mps" else device
