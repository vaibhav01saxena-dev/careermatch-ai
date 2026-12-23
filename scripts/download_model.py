"""Download only the required ONNX CPU files for sentence-transformers/all-MiniLM-L6-v2.

Uses huggingface_hub when installed, and falls back to Python stdlib urllib so
serverless buildCommand hooks work before pip installs function dependencies.
"""

from pathlib import Path
import urllib.request

MODEL_REPO = "sentence-transformers/all-MiniLM-L6-v2"
# Pinned revision for reproducible lightweight ONNX downloads
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
TARGET_DIR = Path(__file__).resolve().parents[1] / "data" / "models" / "all-MiniLM-L6-v2"

REQUIRED_PATTERNS = [
    "onnx/model.onnx",
    "1_Pooling/config.json",
    "config.json",
    "config_sentence_transformers.json",
    "sentence_bert_config.json",
    "modules.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.txt",
    "README.md",
]


def _download_with_urllib() -> str:
    for rel_path in REQUIRED_PATTERNS:
        dest = TARGET_DIR / rel_path
        if dest.exists() and dest.stat().st_size > 0:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://huggingface.co/{MODEL_REPO}/resolve/{MODEL_REVISION}/{rel_path}"
        req = urllib.request.Request(url, headers={"User-Agent": "CareerMatchAI-Build/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
    return str(TARGET_DIR)


def main() -> None:
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    try:
        from huggingface_hub import snapshot_download

        path = snapshot_download(
            repo_id=MODEL_REPO,
            revision=MODEL_REVISION,
            local_dir=str(TARGET_DIR),
            allow_patterns=REQUIRED_PATTERNS,
        )
    except ImportError:
        path = _download_with_urllib()
    print(f"Minimal ONNX model cached at: {path}")


if __name__ == "__main__":
    main()
