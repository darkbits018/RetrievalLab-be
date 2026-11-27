from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from app.core.config import settings
from app.schemas.evaluation import (
    BenchmarkCreate,
    BenchmarkDataset,
    EvaluationRequest,
    EvaluationResponse,
    EvaluationRun,
)
from app.services.workspace_session import scoped_root


class EvaluationStore:
    def __init__(self, root: Path = settings.evaluation_storage_dir) -> None:
        self.root = root
        self.benchmarks_dir = root / "benchmarks"
        self.runs_dir = root / "runs"

    @staticmethod
    def _load(path: Path, model):
        return model.model_validate_json(path.read_text(encoding="utf-8"))

    @staticmethod
    def _atomic_write(path: Path, contents: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(contents, encoding="utf-8")
        temporary.replace(path)

    def create_benchmark(self, payload: BenchmarkCreate) -> BenchmarkDataset:
        record = BenchmarkDataset(
            **payload.model_dump(), id=str(uuid4()), created_at=datetime.now(timezone.utc)
        )
        self._atomic_write(self.benchmarks_dir / f"{record.id}.json", record.model_dump_json(indent=2))
        return record

    def get_benchmark(self, benchmark_id: str) -> BenchmarkDataset | None:
        try:
            safe_id = str(UUID(benchmark_id))
        except ValueError:
            return None
        path = self.benchmarks_dir / f"{safe_id}.json"
        return self._load(path, BenchmarkDataset) if path.is_file() else None

    def list_benchmarks(self) -> list[BenchmarkDataset]:
        if not self.benchmarks_dir.exists():
            return []
        items = [self._load(path, BenchmarkDataset) for path in self.benchmarks_dir.glob("*.json")]
        return sorted(items, key=lambda item: item.created_at, reverse=True)

    def save_run(self, request: EvaluationRequest, result: EvaluationResponse,
                 benchmark_id: str | None = None) -> EvaluationRun:
        run_id = str(uuid4())
        created_at = datetime.now(timezone.utc)
        result = result.model_copy(update={
            "run_id": run_id,
            "benchmark_id": benchmark_id,
            "created_at": created_at,
        })
        run = EvaluationRun(id=run_id, benchmark_id=benchmark_id, created_at=created_at,
                            request=request, result=result)
        self._atomic_write(self.runs_dir / f"{run.id}.json", run.model_dump_json(indent=2))
        return run

    def get_run(self, run_id: str) -> EvaluationRun | None:
        try:
            safe_id = str(UUID(run_id))
        except ValueError:
            return None
        path = self.runs_dir / f"{safe_id}.json"
        return self._load(path, EvaluationRun) if path.is_file() else None

    def list_runs(self, limit: int = 100) -> list[EvaluationRun]:
        if not self.runs_dir.exists():
            return []
        items = [self._load(path, EvaluationRun) for path in self.runs_dir.glob("*.json")]
        return sorted(items, key=lambda item: item.created_at, reverse=True)[:limit]

    def count_runs(self) -> int:
        return sum(1 for _ in self.runs_dir.glob("*.json")) if self.runs_dir.exists() else 0


evaluation_store = EvaluationStore()


def get_evaluation_store(workspace_id: str) -> EvaluationStore:
    return EvaluationStore(scoped_root(settings.evaluation_storage_dir, workspace_id))
