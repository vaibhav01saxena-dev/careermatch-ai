"""Semantic embedding similarity matcher with local cache and CPU inference."""

import hashlib
import logging
import math
import os
import threading
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel

from backend.app.ml.skill_extractor import preprocess_text

logger = logging.getLogger(__name__)

_DEFAULT_MAX_SEQ_LENGTH = 256
_SPECIAL_TOKENS_COUNT = 2  # [CLS] and [SEP]
_DEFAULT_OVERLAP_TOKENS = 32
_MAX_CHUNKS_PER_DOC = 24


class SemanticModelLoadError(RuntimeError):
    """Raised when the semantic embedding model cannot be loaded or fails inference."""


class ModelReadinessStatus(BaseModel):
    """Sanitized readiness status for the semantic embedding model."""

    ready: bool
    model_name: str
    semantic_available: bool
    backend: str | None = None
    cached_locally: bool
    message: str


class _OnnxSentenceEncoder:
    """CPU-only ONNX Runtime encoder matching all-MiniLM-L6-v2 mean pooling."""

    max_seq_length: int = _DEFAULT_MAX_SEQ_LENGTH

    def __init__(self, model_dir: Path) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        onnx_path = model_dir / "onnx" / "model.onnx"
        tokenizer_path = model_dir / "tokenizer.json"
        if not onnx_path.exists() or not tokenizer_path.exists():
            raise FileNotFoundError("Cached ONNX model or tokenizer.json missing.")

        self._tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self._tokenizer.enable_truncation(max_length=self.max_seq_length)
        self._tokenizer.enable_padding(length=self.max_seq_length)

        sess_options = ort.SessionOptions()
        sess_options.intra_op_num_threads = min(4, os.cpu_count() or 2)
        sess_options.graph_optimization_level = (
            ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        )
        self._session = ort.InferenceSession(
            str(onnx_path),
            sess_options=sess_options,
            providers=["CPUExecutionProvider"],
        )

    def chunk_text(
        self,
        text: str,
        overlap_tokens: int = _DEFAULT_OVERLAP_TOKENS,
        max_chunks: int = _MAX_CHUNKS_PER_DOC,
    ) -> list[str]:
        """Split text into overlapping chunks respecting the 256-token limit and special tokens."""
        chunks, _ = self.chunk_text_with_status(
            text, overlap_tokens=overlap_tokens, max_chunks=max_chunks
        )
        return chunks

    def chunk_text_with_status(
        self,
        text: str,
        overlap_tokens: int = _DEFAULT_OVERLAP_TOKENS,
        max_chunks: int = _MAX_CHUNKS_PER_DOC,
    ) -> tuple[list[str], bool]:
        """Split text into overlapping chunks and report whether max_chunks truncated the tail."""
        cleaned = text.strip()
        if not cleaned:
            return [], False

        max_content_tokens = max(16, self.max_seq_length - _SPECIAL_TOKENS_COUNT)
        # Temporarily disable truncation/padding to inspect full token offsets.
        self._tokenizer.no_truncation()
        self._tokenizer.no_padding()
        try:
            full_encoding = self._tokenizer.encode(cleaned, add_special_tokens=False)
        finally:
            self._tokenizer.enable_truncation(max_length=self.max_seq_length)
            self._tokenizer.enable_padding(length=self.max_seq_length)

        total_tokens = len(full_encoding.ids)
        if total_tokens <= max_content_tokens:
            return [cleaned], False

        offsets = full_encoding.offsets
        step = max(1, max_content_tokens - overlap_tokens)
        chunks: list[str] = []
        truncated = False
        for start_tok in range(0, total_tokens, step):
            end_tok = min(total_tokens, start_tok + max_content_tokens)
            char_start = offsets[start_tok][0]
            char_end = offsets[end_tok - 1][1]
            segment = cleaned[char_start:char_end].strip()
            if segment:
                chunks.append(segment)
            if end_tok >= total_tokens:
                break
            if len(chunks) >= max_chunks:
                truncated = True
                break
        return (chunks or [cleaned]), truncated

    def encode(self, texts: list[str]) -> np.ndarray:
        """Encode texts into L2-normalized 384-d embeddings."""
        encodings = self._tokenizer.encode_batch(texts)
        input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
        attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        token_type_ids = np.zeros_like(input_ids, dtype=np.int64)

        outputs = self._session.run(
            None,
            {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
                "token_type_ids": token_type_ids,
            },
        )
        token_embeddings = outputs[0]
        mask_expanded = np.expand_dims(attention_mask, -1).astype(np.float32)
        summed = np.sum(token_embeddings * mask_expanded, axis=1)
        counts = np.clip(mask_expanded.sum(axis=1), a_min=1e-9, a_max=None)
        pooled = summed / counts
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        return pooled / np.clip(norms, a_min=1e-9, a_max=None)


def _chunk_words_fallback(
    text: str,
    chunk_words: int = 160,
    overlap_words: int = 24,
    max_chunks: int = _MAX_CHUNKS_PER_DOC,
) -> list[str]:
    """Fallback word-level overlapping chunker when no HF tokenizer is attached."""
    words = text.split()
    if not words:
        return []
    if len(words) <= chunk_words:
        return [" ".join(words)]

    step = max(1, chunk_words - overlap_words)
    chunks: list[str] = []
    for start in range(0, len(words), step):
        segment = words[start : start + chunk_words]
        chunks.append(" ".join(segment))
        if start + chunk_words >= len(words) or len(chunks) >= max_chunks:
            break
    return chunks


class SemanticMatcher:
    """Lazy-loaded, thread-safe semantic similarity scorer on CPU."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        local_model_path: Path | None = None,
        model_cache_dir: Path | None = None,
        device: str = "cpu",
        max_concurrent_inference: int = 4,
    ) -> None:
        self.model_name = model_name
        self.local_model_path = local_model_path
        self.model_cache_dir = model_cache_dir
        self.device = device
        self._model: Any = None
        self._backend: str | None = None
        self._last_error: str | None = None
        self.last_chunk_truncated: bool = False
        self._lock = threading.Lock()
        self._inference_semaphore = threading.Semaphore(max(1, max_concurrent_inference))
        self._embedding_cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self._cache_max_items = 64

    def is_cached_locally(self) -> bool:
        """Return True if a local cached model directory exists."""
        if self.local_model_path is not None and self.local_model_path.exists():
            return (
                (self.local_model_path / "onnx" / "model.onnx").exists()
                or (self.local_model_path / "model.safetensors").exists()
                or (self.local_model_path / "pytorch_model.bin").exists()
            )
        return False

    def _get_model(self) -> Any:
        """Load the embedding model once per instance using CPU inference."""
        if self._model is not None:
            return self._model

        with self._lock:
            if self._model is not None:
                return self._model

            # 1. Prefer cached ONNX Runtime CPU encoder when available (avoids torch DLL blocks).
            if (
                self.local_model_path is not None
                and (self.local_model_path / "onnx" / "model.onnx").exists()
            ):
                try:
                    logger.info(
                        "Loading cached ONNX CPU model from %s",
                        self.local_model_path.name,
                    )
                    self._model = _OnnxSentenceEncoder(self.local_model_path)
                    self._backend = "onnxruntime-cpu"
                    self._last_error = None
                    return self._model
                except Exception as exc:
                    logger.warning(
                        "ONNX CPU load failed (%s); attempting SentenceTransformer.",
                        type(exc).__name__,
                    )

            # 2. Fall back to SentenceTransformer on CPU (local path if cached, else HF hub).
            try:
                from sentence_transformers import SentenceTransformer

                source = (
                    str(self.local_model_path)
                    if self.is_cached_locally() and self.local_model_path is not None
                    else self.model_name
                )
                cache_folder = (
                    str(self.model_cache_dir)
                    if self.model_cache_dir is not None
                    else None
                )
                self._model = SentenceTransformer(
                    source,
                    device=self.device,
                    cache_folder=cache_folder,
                )
                self._backend = "sentence-transformers-cpu"
                self._last_error = None
                return self._model
            except Exception as exc:
                self._last_error = (
                    f"Semantic model unavailable ({type(exc).__name__})."
                )
                logger.error(
                    "Failed to load semantic model '%s': %s",
                    self.model_name,
                    type(exc).__name__,
                )
                raise SemanticModelLoadError(
                    "Semantic embedding model could not be loaded."
                ) from exc

    def chunk_document(self, text: str) -> list[str]:
        """Split a document into tokenizer-aware overlapping chunks within model limits."""
        chunks, _ = self._chunk_document_with_status(text)
        return chunks

    def _chunk_document_with_status(self, text: str) -> tuple[list[str], bool]:
        cleaned = preprocess_text(text)
        if not cleaned:
            return [], False

        model = self._get_model()
        if hasattr(model, "chunk_text_with_status"):
            return model.chunk_text_with_status(cleaned)
        if hasattr(model, "chunk_text"):
            return model.chunk_text(cleaned), False
        chunks = _chunk_words_fallback(cleaned)
        truncated = len(cleaned.split()) > (_MAX_CHUNKS_PER_DOC * 136 + 24)
        return chunks, truncated

    def check_readiness(self) -> ModelReadinessStatus:
        """Attempt initialization if needed and return sanitized readiness status."""
        cached = self.is_cached_locally()
        try:
            self._get_model()
            return ModelReadinessStatus(
                ready=True,
                model_name=self.model_name,
                semantic_available=True,
                backend=self._backend or "custom",
                cached_locally=cached,
                message="Semantic embedding model is loaded and ready on CPU.",
            )
        except SemanticModelLoadError:
            return ModelReadinessStatus(
                ready=False,
                model_name=self.model_name,
                semantic_available=False,
                backend=None,
                cached_locally=cached,
                message=self._last_error or "Semantic embedding model is unavailable.",
            )

    def encode_texts(self, texts: list[str]) -> np.ndarray:
        """Generate L2-normalized embedding vectors with bounded SHA-256 in-memory caching."""
        if not texts:
            return np.empty((0, 0), dtype=float)

        model = self._get_model()
        hashes = [hashlib.sha256(t.encode("utf-8")).hexdigest() for t in texts]
        results: list[np.ndarray | None] = [None] * len(texts)
        missing_indices: list[int] = []
        missing_texts: list[str] = []

        with self._lock:
            for idx, h in enumerate(hashes):
                cached_vec = self._embedding_cache.get(h)
                if cached_vec is not None:
                    self._embedding_cache.move_to_end(h)
                    results[idx] = cached_vec
                else:
                    missing_indices.append(idx)
                    missing_texts.append(texts[idx])

        if missing_texts:
            try:
                with self._inference_semaphore:
                    encoded = np.asarray(model.encode(missing_texts), dtype=float)
            except Exception as exc:
                logger.error("Semantic inference failed: %s", type(exc).__name__)
                raise SemanticModelLoadError(
                    "Semantic embedding inference failed."
                ) from exc

            if encoded.ndim != 2 or encoded.shape[0] != len(missing_texts):
                raise SemanticModelLoadError("Unexpected embedding output shape.")

            # Ensure L2 normalization regardless of backend.
            norms = np.linalg.norm(encoded, axis=1, keepdims=True)
            encoded = encoded / np.clip(norms, a_min=1e-9, a_max=None)

            with self._lock:
                for pos, orig_idx in enumerate(missing_indices):
                    vec = encoded[pos]
                    results[orig_idx] = vec
                    h = hashes[orig_idx]
                    self._embedding_cache[h] = vec
                    self._embedding_cache.move_to_end(h)
                    if len(self._embedding_cache) > self._cache_max_items:
                        self._embedding_cache.popitem(last=False)

        return np.vstack([r for r in results if r is not None])

    def compute_similarity(self, resume_text: str, job_text: str) -> float:
        """Compute whole-document semantic similarity (0-100) using overlapping chunks.

        Aggregation formula:
            Given L2-normalized chunk embeddings R (m x d) and J (n x d), let
            S = R @ J.T be the chunk-pair cosine similarity matrix:
              - job_coverage    = mean_j(max_i S[i, j])   (50% weight)
              - doc_alignment   = cos(mean(R), mean(J))   (30% weight)
              - resume_relevance = mean_i(max_j S[i, j])  (20% weight)

        When both documents fit in a single chunk (m=1, n=1), all three terms
        equal S[0, 0], preserving single-passage behavior while ensuring long
        resumes and job descriptions are evaluated across their full content.
        """
        resume_chunks, res_trunc = self._chunk_document_with_status(resume_text)
        jd_chunks, jd_trunc = self._chunk_document_with_status(job_text)
        self.last_chunk_truncated = res_trunc or jd_trunc
        if self.last_chunk_truncated:
            logger.warning(
                "Document exceeded %d-chunk semantic limit; trailing passages were capped.",
                _MAX_CHUNKS_PER_DOC,
            )
        if not resume_chunks or not jd_chunks:
            return 0.0

        all_embs = self.encode_texts(resume_chunks + jd_chunks)
        r_embs = all_embs[: len(resume_chunks)]
        j_embs = all_embs[len(resume_chunks) :]

        sim_matrix = np.clip(np.matmul(r_embs, j_embs.T), 0.0, 1.0)
        job_coverage = float(np.mean(np.max(sim_matrix, axis=0)))
        resume_relevance = float(np.mean(np.max(sim_matrix, axis=1)))

        r_mean = np.mean(r_embs, axis=0)
        j_mean = np.mean(j_embs, axis=0)
        r_norm = float(np.linalg.norm(r_mean))
        j_norm = float(np.linalg.norm(j_mean))
        if r_norm > 0.0 and j_norm > 0.0:
            doc_alignment = max(
                0.0, min(1.0, float(np.dot(r_mean, j_mean) / (r_norm * j_norm)))
            )
        else:
            doc_alignment = 0.0

        similarity = 0.5 * job_coverage + 0.3 * doc_alignment + 0.2 * resume_relevance
        if not math.isfinite(similarity):
            return 0.0

        clamped = max(0.0, min(1.0, similarity))
        return round(clamped * 100.0, 2)


@lru_cache
def get_semantic_matcher(
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    local_model_path: str | None = None,
    model_cache_dir: str | None = None,
    device: str = "cpu",
    max_concurrent_inference: int = 4,
) -> SemanticMatcher:
    """Return a cached SemanticMatcher so the model is loaded once per process."""
    return SemanticMatcher(
        model_name=model_name,
        local_model_path=Path(local_model_path) if local_model_path else None,
        model_cache_dir=Path(model_cache_dir) if model_cache_dir else None,
        device=device,
        max_concurrent_inference=max_concurrent_inference,
    )
