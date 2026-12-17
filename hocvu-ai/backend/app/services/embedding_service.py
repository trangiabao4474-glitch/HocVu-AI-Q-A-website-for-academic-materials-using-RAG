"""One E5 model per process. Loading and inference run outside the event loop."""

import logging
import os
import re
from threading import Lock
from typing import TYPE_CHECKING

import numpy as np

from ..config import Settings
from ..schemas.document import EmbeddingStatus

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

log = logging.getLogger(__name__)
E5 = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


class Embeddings:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.folder = settings.hf_cache_dir / settings.embedding_model
        self.model: SentenceTransformer | None = None
        self.lock = Lock()
        self._tokenizer = None
        self.status = EmbeddingStatus(
            status="loading",
            model_name=settings.embedding_model,
            message="Đang chuẩn bị mô hình ngữ nghĩa.",
        )
        self._load_tokenizer()

    def _load_tokenizer(self) -> None:
        path = self.folder / "tokenizer.json"
        if self._tokenizer is None and path.exists():
            try:
                from tokenizers import Tokenizer

                tokenizer = Tokenizer.from_file(str(path))
                tokenizer.no_truncation()
                tokenizer.no_padding()
                self._tokenizer = tokenizer
            except Exception:
                log.exception("event=tokenizer_error")

    def offsets(self, text: str) -> list[tuple[int, int]]:
        if self._tokenizer is None:
            return [m.span() for m in re.finditer(r"\w+|[^\s\w]", text)]
        return self._tokenizer.encode(text, add_special_tokens=False).offsets

    def load(self, download: bool = True) -> None:
        """Load local safetensors, optionally downloading a missing snapshot once."""
        with self.lock:
            if self.model is not None:
                return
            try:
                required = ("model.safetensors", "tokenizer.json", "config.json", "modules.json")
                if download and not all((self.folder / name).is_file() for name in required):
                    from huggingface_hub import snapshot_download

                    snapshot_download(
                        self.settings.embedding_model,
                        revision=REVISION if self.settings.embedding_model == E5 else None,
                        local_dir=self.folder,
                        allow_patterns=["*.json", "model.safetensors", "sentencepiece.bpe.model"],
                        ignore_patterns=["onnx/*", "openvino/*"],
                    )
                self._load_tokenizer()
                if self._tokenizer is None or not (self.folder / "model.safetensors").is_file():
                    raise FileNotFoundError("Missing E5 tokenizer or safetensors")
                import faiss
                import torch
                from sentence_transformers import SentenceTransformer

                log.info("event=vector_backend version=%s", faiss.__version__)
                device = self.settings.embedding_device
                if device == "auto":
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                if device == "cpu":
                    torch.set_num_threads(min(4, os.cpu_count() or 1))
                model = SentenceTransformer(str(self.folder), device=device, local_files_only=True)
                if self.settings.chunk_size + 8 > model.max_seq_length:
                    raise ValueError("CHUNK_SIZE exceeds model context")
                self.model = model
                self.status = self.status.model_copy(
                    update={
                        "status": "ready",
                        "device": device,
                        "message": "Mô hình ngữ nghĩa đã sẵn sàng.",
                    }
                )
                log.info("event=embedding_ready device=%s dimension=%s", device, self.dimension)
            except Exception:
                self.fail()

    def fail(self) -> None:
        log.exception("event=embedding_unavailable fallback=bm25")
        self.status = self.status.model_copy(
            update={
                "status": "unavailable",
                "message": "Không thể dùng mô hình ngữ nghĩa. Đang dùng BM25.",
            }
        )

    @property
    def dimension(self) -> int:
        if self.model is None:
            raise RuntimeError("Embedding model is not ready")
        return int(self.model.get_embedding_dimension())

    def encode(self, texts: list[str], *, query: bool = False) -> np.ndarray:
        with self.lock:
            if self.model is None:
                raise RuntimeError("Embedding model is not ready")
            prefix = "query: " if query else "passage: "
            matrix = self.model.encode(
                [prefix + text for text in texts],
                batch_size=16,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            return np.ascontiguousarray(matrix, dtype=np.float32)
