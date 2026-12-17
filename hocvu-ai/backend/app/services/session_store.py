"""Transactional in-memory sessions, one lock per active writer."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic
from uuid import uuid4

from ..config import DATA, Settings
from ..schemas.document import Chunk, Document
from .chunking import make_document
from .embedding_service import Embeddings
from .hybrid_retriever import Retriever
from .text_preprocessing import normalize

SAMPLES = {
    "dang-ky-hoc-phan": "Đăng ký học phần",
    "bao-luu-ket-qua": "Bảo lưu kết quả học tập",
    "hoc-bong": "Học bổng khuyến khích học tập",
}
Parsed = tuple[Document, list[Chunk]]


@dataclass(frozen=True)
class Corpus:
    documents: list[Document] = field(default_factory=list)
    retriever: Retriever | None = None

    @property
    def chunks(self) -> list[Chunk]:
        return self.retriever.chunks if self.retriever else []

    @property
    def sample(self) -> bool:
        return bool(self.documents and self.documents[0].is_sample)


@dataclass
class Session:
    corpus: Corpus = field(default_factory=Corpus)
    lock: Lock = field(default_factory=Lock)
    last_used: float = field(default_factory=monotonic)
    users: int = 0


class SessionStore:
    def __init__(self, settings: Settings, model: Embeddings):
        self.settings = settings
        self.model = model
        self._sessions: dict[str, Session] = {}
        self._guard = Lock()
        self._sample_lock = Lock()
        self._samples: dict[bool, list[Parsed]] = {}

    def cleanup(self) -> None:
        cutoff = monotonic() - self.settings.session_ttl_seconds
        with self._guard:
            expired = [
                key for key, s in self._sessions.items() if not s.users and s.last_used < cutoff
            ]
            for key in expired:
                del self._sessions[key]

    @contextmanager
    def _lease(self, sid: str) -> Iterator[Session]:
        with self._guard:
            session = self._sessions.get(sid)
            if session is None or (
                not session.users
                and monotonic() - session.last_used >= self.settings.session_ttl_seconds
            ):
                session = self._sessions[sid] = Session()
            session.users += 1
        try:
            with session.lock:
                yield session
        finally:
            with self._guard:
                session.users -= 1
                session.last_used = monotonic()

    def read(self, sid: str) -> Corpus:
        with self._lease(sid) as session:
            return session.corpus

    def _update(self, sid: str, build: Callable[[Corpus], Corpus]) -> Corpus:
        with self._lease(sid) as session:
            # No partial replacement if parsing, BM25 or FAISS construction raises.
            updated = build(session.corpus)
            session.corpus = updated
            return updated

    def _index(self, docs: list[Document], chunks: list[Chunk], old: Corpus) -> Corpus:
        if not chunks:
            return Corpus()
        previous = old.retriever.vectors if old.retriever else None
        return Corpus(docs, Retriever(chunks, self.settings, self.model, previous))

    def sample_corpus(self) -> Corpus:
        ready = self.model.status.status == "ready"
        with self._sample_lock:
            if ready not in self._samples:
                self._samples[ready] = [
                    make_document(
                        (DATA / "samples" / f"quy-dinh-{key}.pdf").read_bytes(),
                        f"sample-{key}",
                        f"Quy định {title} (Dữ liệu minh họa)",
                        True,
                        self.model,
                        self.settings,
                    )
                    for key, title in SAMPLES.items()
                ]
            parsed = self._samples[ready]
        return self._index(
            [d for d, _ in parsed], [c for _, chunks in parsed for c in chunks], Corpus()
        )

    def activate(self, sid: str, only_if_empty: bool = False) -> Corpus:
        def build(old: Corpus) -> Corpus:
            if (old.documents and only_if_empty) or (
                old.sample and len(old.documents) == len(SAMPLES)
            ):
                return old
            return self.sample_corpus()

        return self._update(sid, build)

    def upload(self, sid: str, files: list[tuple[str, bytes]]) -> tuple[Corpus, list[Document]]:
        def build(old: Corpus) -> Corpus:
            parsed = [
                make_document(
                    data, "upload-" + uuid4().hex, normalize(name), False, self.model, self.settings
                )
                for name, data in files
            ]
            added.extend(doc for doc, _ in parsed)
            # Retain distinct same-name uploads in a batch. A later batch replaces that name.
            names = {d.doc_name for d in added}
            docs = [d for d in old.documents if not d.is_sample and d.doc_name not in names]
            chunks = [c for c in old.chunks if not c.is_sample and c.doc_name not in names]
            return self._index(docs + added, chunks + [c for _, part in parsed for c in part], old)

        added: list[Document] = []
        return self._update(sid, build), added

    def remove(self, sid: str, doc_id: str) -> Corpus:
        return self._update(
            sid,
            lambda old: self._index(
                [d for d in old.documents if d.doc_id != doc_id],
                [c for c in old.chunks if c.doc_id != doc_id],
                old,
            ),
        )

    def clear(self, sid: str) -> Corpus:
        return self._update(sid, lambda _: Corpus())
