"""Download only the required ONNX CPU files for sentence-transformers/all-MiniLM-L6-v2."""

from pathlib import Path
from huggingface_hub import snapshot_download

MODEL_REPO = "sentence-transformers/all-MiniLM-L6-v2"
# Pinned revision for reproducible lightweight ONNX downloads
MODEL_REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f1619955"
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


def main() -> None:
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    path = snapshot_download(
        repo_id=MODEL_REPO,
        revision=MODEL_REVISION,
        local_dir=str(TARGET_DIR),
        allow_patterns=REQUIRED_PATTERNS,
    )
    print(f"Minimal ONNX model cached at: {path}")


if __name__ == "__main__":
    main()
