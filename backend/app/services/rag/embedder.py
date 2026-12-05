"""Sentence Transformers embedding generator with ONNX Runtime fallback for restricted Windows hosts."""

from functools import lru_cache
from typing import Protocol

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)


class _EmbeddingBackend(Protocol):
    def encode_normalized(self, texts: list[str]) -> list[list[float]]: ...
    def dimension(self) -> int: ...


class _SentenceTransformersBackend:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading SentenceTransformer embedding model=%s", model_name)
        self._model = SentenceTransformer(model_name)

    def encode_normalized(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [vec.tolist() for vec in vectors]

    def dimension(self) -> int:
        dim = self._model.get_sentence_embedding_dimension()
        if not dim:
            raise ValueError("Could not determine SentenceTransformer embedding dimension")
        return int(dim)


class _OnnxMiniLMBackend:
    """Runs the official HuggingFace ONNX weights for SentenceTransformer models when Torch DLLs are blocked."""

    def __init__(self, model_name: str) -> None:
        from huggingface_hub import hf_hub_download
        import onnxruntime as ort
        from tokenizers import Tokenizer

        logger.info("Loading ONNX embedding backend for model=%s", model_name)
        tokenizer_path = hf_hub_download(repo_id=model_name, filename="tokenizer.json")
        onnx_path = hf_hub_download(repo_id=model_name, filename="onnx/model.onnx")

        self._tokenizer = Tokenizer.from_file(tokenizer_path)
        self._tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        self._tokenizer.enable_truncation(max_length=256)
        self._session = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        self._dim = int(self._session.get_outputs()[0].shape[-1] or 384)

    def encode_normalized(self, texts: list[str]) -> list[list[float]]:
        encodings = self._tokenizer.encode_batch(texts)
        input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
        attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        token_type_ids = np.zeros_like(input_ids, dtype=np.int64)

        input_names = {inp.name for inp in self._session.get_inputs()}
        feed = {"input_ids": input_ids, "attention_mask": attention_mask}
        if "token_type_ids" in input_names:
            feed["token_type_ids"] = token_type_ids

        token_embeddings = self._session.run(None, feed)[0]  # (batch, seq, hidden)
        mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
        summed = np.sum(token_embeddings * mask_expanded, axis=1)
        counts = np.clip(mask_expanded.sum(axis=1), a_min=1e-9, a_max=None)
        pooled = summed / counts
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        normalized = pooled / np.clip(norms, a_min=1e-12, a_max=None)
        return normalized.tolist()

    def dimension(self) -> int:
        return self._dim


@lru_cache(maxsize=2)
def get_embedding_model(model_name: str) -> _EmbeddingBackend:
    """Lazy-load SentenceTransformer, falling back to ONNX Runtime if Torch DLL loading is blocked."""
    try:
        return _SentenceTransformersBackend(model_name)
    except OSError as exc:
        logger.warning(
            "PyTorch/SentenceTransformer DLL unavailable (%s); using ONNX Runtime backend for %s",
            exc,
            model_name,
        )
        return _OnnxMiniLMBackend(model_name)


def embed_texts(texts: list[str], model_name: str) -> list[list[float]]:
    """Generate L2-normalized dense embeddings suitable for cosine similarity search."""
    if not texts:
        return []
    backend = get_embedding_model(model_name)
    return backend.encode_normalized(texts)


def get_embedding_dimension(model_name: str) -> int:
    """Return vector output dimension for the configured embedding model."""
    backend = get_embedding_model(model_name)
    return backend.dimension()
