import hashlib
import json
import re
from pathlib import Path
from uuid import uuid4

from app.core.config import settings
from app.retrieval.chunking import TextChunk


class EmbeddingStore:
    """File-backed cache of normalized chunk vectors, keyed by model and content."""

    def __init__(self, root: Path = settings.embedding_storage_dir) -> None:
        self.root = root

    def _paths(self, document_id: str, model_name: str) -> tuple[Path, Path]:
        model_key = hashlib.sha256(model_name.encode("utf-8")).hexdigest()[:16]
        doc_key = re.sub(r"[^a-zA-Z0-9_-]", "_", document_id)
        folder = self.root / model_key
        return folder / f"{doc_key}.npy", folder / f"{doc_key}.json"

    @staticmethod
    def _digest(chunks: list[TextChunk]) -> str:
        content = "\0".join(f"{chunk.index}:{chunk.start_char}:{chunk.end_char}:{chunk.text}" for chunk in chunks)
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def get_or_create(self, document_id: str, model_name: str, chunks: list[TextChunk], model):
        import numpy as np

        vector_path, metadata_path = self._paths(document_id, model_name)
        digest = self._digest(chunks)
        if vector_path.is_file() and metadata_path.is_file():
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                vectors = np.load(vector_path, allow_pickle=False)
                if metadata.get("digest") == digest and metadata.get("count") == len(chunks) and vectors.shape[0] == len(chunks):
                    return vectors
            except (OSError, ValueError, json.JSONDecodeError):
                pass
        vectors = model.encode(
            [chunk.text for chunk in chunks], normalize_embeddings=True,
            convert_to_numpy=True, show_progress_bar=False,
        )
        vectors = np.asarray(vectors, dtype=np.float32)
        vector_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_vector = vector_path.with_name(f"{vector_path.stem}.{uuid4().hex}.tmp.npy")
        with temporary_vector.open("wb") as output:
            np.save(output, vectors, allow_pickle=False)
        temporary_vector.replace(vector_path)
        temporary_metadata = metadata_path.with_name(f"{metadata_path.stem}.{uuid4().hex}.tmp.json")
        temporary_metadata.write_text(json.dumps({"digest": digest, "count": len(chunks), "model": model_name}), encoding="utf-8")
        temporary_metadata.replace(metadata_path)
        return vectors


embedding_store = EmbeddingStore()
