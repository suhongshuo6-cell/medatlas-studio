"""Install the optional local model on Apple Silicon using verified public releases."""
import hashlib
import os
import platform
import subprocess
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

from adapter import CACHE, MODEL, RUNTIME

MODEL_URL = ("https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/"
             "91cad51170dc346986eccefdc2dd33a9da36ead9/" + MODEL.name)
MODEL_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
RUNTIME_URL = ("https://github.com/ggml-org/llama.cpp/releases/download/b12760/"
               "llama-b12760-bin-macos-arm64.tar.gz")
RUNTIME_SHA = "396fb1c5baef44c8b6b70d43c11df7cee4935010748df7803da5b924761c9c60"


def digest(path):
    with path.open("rb") as f:
        state = hashlib.sha256()
        for block in iter(lambda: f.read(4 << 20), b""):
            state.update(block)
    return state.hexdigest()


def download(url, dest, sha):
    if dest.is_file() and digest(dest) == sha:
        return
    partial = dest.with_suffix(dest.suffix + ".partial")
    print(f"下载 {dest.name}", flush=True)
    subprocess.run(["curl", "-fL", "--show-error", "--retry", "2", "-o", str(partial), url],
                   check=True)
    if digest(partial) != sha:
        raise SystemExit(f"{dest.name} 的 SHA256 校验失败，请重新运行安装。")
    os.replace(partial, dest)


def main():
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        raise SystemExit("此安装器适用于 Apple Silicon Mac。")
    CACHE.mkdir(exist_ok=True, parents=True)
    archive = CACHE / "llama-b12760.tar.gz"
    download(RUNTIME_URL, archive, RUNTIME_SHA)
    if not RUNTIME.is_file():
        with TemporaryDirectory(dir=CACHE) as temp, tarfile.open(archive, "r:gz") as tar:
            tar.extractall(temp, filter="data")
            os.replace(Path(temp) / RUNTIME.parent.name, RUNTIME.parent)
    download(MODEL_URL, MODEL, MODEL_SHA)
    print(f"已安装 Qwen2.5-1.5B-Instruct Q4_K_M。模型缓存位于 {CACHE}")


if __name__ == "__main__":
    if sys.version_info < (3, 12):
        raise SystemExit("请使用项目的 Python 3.12 或更高版本运行此安装器。")
    main()
