"""
模型下载工具
支持 HuggingFace 镜像 / 代理 / 直连
"""

import os


def download_model(model_name: str = "BAAI/bge-m3") -> str:
    """
    下载并缓存 embedding 模型
    返回缓存路径
    """
    hf_endpoint = os.environ.get("HF_ENDPOINT", "")
    proxy = os.environ.get("HTTPS_PROXY", os.environ.get("HTTP_PROXY", ""))

    print(f"Model:   {model_name}")
    if hf_endpoint:
        print(f"Mirror:  {hf_endpoint}")
    elif proxy:
        print(f"Proxy:   {proxy}")
    else:
        print(f"Mode:    direct (HuggingFace)")
    print()

    from huggingface_hub import snapshot_download

    path = snapshot_download(
        repo_id=model_name,
        resume_download=True,
    )

    print(f"\n下载完成! 缓存: {path}")
    return path


if __name__ == "__main__":
    import sys
    model = sys.argv[1] if len(sys.argv) > 1 else "BAAI/bge-m3"
    download_model(model)
