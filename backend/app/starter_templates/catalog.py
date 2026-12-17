from __future__ import annotations

from app.starter_templates.base import StarterTemplate, TemplateFile, validate_project_files

_DATA_LEAKAGE_CHURN = StarterTemplate(
    slug="data_leakage_churn",
    name="Customer Churn Preprocessing Pipeline",
    category="debugging",
    domain="classical_ml",
    topic_slugs=("classical_ml_models", "model_evaluation"),
    description="Customer churn training pipeline with a subtle preprocessing data-leakage bug.",
    run_instructions="pytest -v",
    relevant_files=("data/preprocessing.py", "models/train.py", "tests/test_preprocessing.py"),
    files=(
        TemplateFile(
            rel_path="README.md",
            content="""# Customer Churn Pipeline

## Context
Our team noticed that offline validation accuracy on the churn model is suspiciously high (~94%),
while production accuracy drops to ~72%.

## Project Structure
- `data/dataset.py` — Synthetic customer churn dataset generator.
- `data/preprocessing.py` — Feature scaling and train/test split logic.
- `models/train.py` — Logistic-style baseline evaluation script.
- `tests/test_preprocessing.py` — Unit tests for preprocessing invariants.

## How to Run
```bash
pytest -v
python -m models.train
```

## Acceptance Criteria
1. Identify why validation metrics are artificially inflated.
2. Ensure no statistics from the test split leak into training transformations.
3. All tests in `tests/test_preprocessing.py` pass without modifying test expectations.
""",
        ),
        TemplateFile(
            rel_path="requirements.txt",
            content="pytest>=8.0.0\n",
        ),
        TemplateFile(
            rel_path="data/__init__.py",
            content="",
        ),
        TemplateFile(
            rel_path="data/dataset.py",
            content="""\"\"\"Synthetic customer churn dataset utilities.\"\"\"

from __future__ import annotations

import random


def load_churn_records(n_samples: int = 120, seed: int = 42) -> list[dict[str, float]]:
    \"\"\"Generate deterministic customer tenure, monthly_spend, and churn label records.\"\"\"
    rng = random.Random(seed)
    records: list[dict[str, float]] = []
    for i in range(n_samples):
        # Introduce a distribution shift in the later records to surface leakage clearly
        base_spend = 45.0 if i < int(n_samples * 0.75) else 140.0
        tenure = rng.uniform(1.0, 48.0)
        spend = base_spend + rng.gauss(0.0, 12.0)
        churn = 1.0 if (spend > 90.0 and tenure < 24.0) else 0.0
        records.append({"tenure": tenure, "monthly_spend": spend, "churn": churn})
    return records
""",
        ),
        TemplateFile(
            rel_path="data/preprocessing.py",
            content="""\"\"\"Feature scaling and dataset splitting for customer churn.\"\"\"

from __future__ import annotations

import math


class StandardScaler:
    \"\"\"Minimal zero-mean, unit-variance feature scaler.\"\"\"

    def __init__(self) -> None:
        self.mean_: list[float] = []
        self.std_: list[float] = []

    def fit(self, rows: list[list[float]]) -> "StandardScaler":
        if not rows:
            raise ValueError("Cannot fit StandardScaler on empty dataset.")
        n_cols = len(rows[0])
        n_rows = len(rows)
        self.mean_ = [sum(r[c] for r in rows) / n_rows for c in range(n_cols)]
        self.std_ = []
        for c in range(n_cols):
            var = sum((r[c] - self.mean_[c]) ** 2 for r in rows) / n_rows
            self.std_.append(math.sqrt(var) or 1.0)
        return self

    def transform(self, rows: list[list[float]]) -> list[list[float]]:
        if not self.mean_:
            raise RuntimeError("Scaler must be fitted before transform.")
        return [
            [(r[c] - self.mean_[c]) / self.std_[c] for c in range(len(r))]
            for r in rows
        ]

    def fit_transform(self, rows: list[list[float]]) -> list[list[float]]:
        return self.fit(rows).transform(rows)


def prepare_splits(
    records: list[dict[str, float]],
    test_ratio: float = 0.25,
) -> tuple[list[list[float]], list[list[float]], list[float], list[float], StandardScaler]:
    \"\"\"Split records into train/test and scale numeric features.\"\"\"
    features = [[r["tenure"], r["monthly_spend"]] for r in records]
    labels = [r["churn"] for r in records]

    # BUG: Fitting the scaler on the entire dataset before splitting leaks test statistics!
    scaler = StandardScaler()
    scaled_all = scaler.fit_transform(features)

    split_idx = int(len(scaled_all) * (1.0 - test_ratio))
    x_train = scaled_all[:split_idx]
    x_test = scaled_all[split_idx:]
    y_train = labels[:split_idx]
    y_test = labels[split_idx:]
    return x_train, x_test, y_train, y_test, scaler
""",
        ),
        TemplateFile(
            rel_path="models/__init__.py",
            content="",
        ),
        TemplateFile(
            rel_path="models/train.py",
            content="""\"\"\"Baseline churn training entrypoint.\"\"\"

from __future__ import annotations

from data.dataset import load_churn_records
from data.preprocessing import prepare_splits


def run_training() -> dict[str, float]:
    records = load_churn_records()
    x_train, x_test, y_train, y_test, scaler = prepare_splits(records)
    return {
        "train_size": float(len(x_train)),
        "test_size": float(len(x_test)),
        "scaler_mean_spend": round(scaler.mean_[1], 3),
        "positive_rate_test": round(sum(y_test) / max(len(y_test), 1), 3),
    }


if __name__ == "__main__":
    print(run_training())
""",
        ),
        TemplateFile(
            rel_path="tests/__init__.py",
            content="",
        ),
        TemplateFile(
            rel_path="tests/test_preprocessing.py",
            content="""from __future__ import annotations

from data.dataset import load_churn_records
from data.preprocessing import prepare_splits


def test_scaler_fits_only_on_training_split() -> None:
    records = load_churn_records(n_samples=120, seed=42)
    x_train, x_test, _, _, scaler = prepare_splits(records, test_ratio=0.25)

    assert len(x_train) == 90
    assert len(x_test) == 30

    # Training split has base_spend ~45.0; test split has base_spend ~140.0.
    # If scaler was fitted only on train, mean_[1] must be close to 45.0, not ~68.75.
    assert scaler.mean_[1] < 60.0, (
        f"Data leakage detected: scaler.mean_[1]={scaler.mean_[1]:.2f} includes test split!"
    )
""",
        ),
    ),
)

_SLOW_INFERENCE_PIPELINE = StarterTemplate(
    slug="slow_inference_pipeline",
    name="Slow Inference & Similarity Pipeline",
    category="code_optimisation",
    domain="model_optimization",
    topic_slugs=("inference_optimization", "numpy_arrays", "algorithms_complexity"),
    description="Working but inefficient inference scoring pipeline with O(N^2) bottlenecks.",
    run_instructions="pytest -v",
    relevant_files=("pipeline/scorer.py", "pipeline/benchmark.py", "tests/test_pipeline.py"),
    files=(
        TemplateFile(
            rel_path="README.md",
            content="""# Inference Scoring Pipeline

## Context
The recommendation scoring endpoint is exceeding its 50ms latency SLA on 1,500 candidate vectors.

## Project Structure
- `pipeline/scorer.py` — Candidate similarity scorer (contains performance bottlenecks).
- `pipeline/benchmark.py` — Simple latency benchmark script.
- `tests/test_pipeline.py` — Correctness and latency regression tests.

## How to Run
```bash
pytest -v
python -m pipeline.benchmark
```

## Acceptance Criteria
1. Preserve exact numerical output (within `1e-6`).
2. Eliminate redundant per-item work and quadratic duplicate scanning.
3. Pass all correctness and latency tests in `tests/test_pipeline.py`.
""",
        ),
        TemplateFile(
            rel_path="requirements.txt",
            content="pytest>=8.0.0\n",
        ),
        TemplateFile(
            rel_path="pipeline/__init__.py",
            content="",
        ),
        TemplateFile(
            rel_path="pipeline/scorer.py",
            content="""\"\"\"Candidate vector similarity scorer.\"\"\"

from __future__ import annotations

import math


def _compute_norm(vec: list[float]) -> float:
    return math.sqrt(sum(v * v for v in vec)) or 1.0


def score_candidates(
    query: list[float],
    candidates: list[list[float]],
    top_k: int = 5,
) -> list[tuple[int, float]]:
    \"\"\"Return top_k (index, cosine_similarity) pairs sorted descending.\"\"\"
    results: list[tuple[int, float]] = []
    for idx, cand in enumerate(candidates):
        # Bottleneck 1: Recomputing query norm inside the candidate loop
        q_norm = _compute_norm(query)
        c_norm = _compute_norm(cand)

        # Bottleneck 2: Redundant duplicate check scanning all previous candidates O(N^2)
        is_duplicate = False
        for prev_idx in range(idx):
            if candidates[prev_idx] == cand:
                is_duplicate = True
                break
        if is_duplicate:
            continue

        dot = sum(q * c for q, c in zip(query, cand))
        sim = dot / (q_norm * c_norm)
        results.append((idx, sim))

    results.sort(key=lambda item: item[1], reverse=True)
    return results[:top_k]
""",
        ),
        TemplateFile(
            rel_path="pipeline/benchmark.py",
            content="""\"\"\"Latency benchmark for candidate scoring.\"\"\"

from __future__ import annotations

import random
import time

from pipeline.scorer import score_candidates


def run_benchmark(n_candidates: int = 1500, dim: int = 32) -> float:
    rng = random.Random(7)
    query = [rng.uniform(-1.0, 1.0) for _ in range(dim)]
    candidates = [[rng.uniform(-1.0, 1.0) for _ in range(dim)] for _ in range(n_candidates)]

    start = time.perf_counter()
    score_candidates(query, candidates, top_k=5)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    print(f"Scored {n_candidates} candidates in {elapsed_ms:.2f} ms")
    return elapsed_ms


if __name__ == "__main__":
    run_benchmark()
""",
        ),
        TemplateFile(
            rel_path="tests/__init__.py",
            content="",
        ),
        TemplateFile(
            rel_path="tests/test_pipeline.py",
            content="""from __future__ import annotations

import time
import random

from pipeline.scorer import score_candidates


def test_scorer_deduplicates_and_ranks() -> None:
    query = [1.0, 0.0]
    candidates = [
        [0.0, 1.0],
        [1.0, 0.0],
        [1.0, 0.0],  # duplicate of idx 1
        [0.7, 0.7],
    ]
    top = score_candidates(query, candidates, top_k=3)
    assert [idx for idx, _ in top] == [1, 3, 0]


def test_scorer_meets_latency_budget() -> None:
    rng = random.Random(123)
    query = [rng.uniform(-1.0, 1.0) for _ in range(32)]
    candidates = [[rng.uniform(-1.0, 1.0) for _ in range(32)] for _ in range(1500)]

    start = time.perf_counter()
    top = score_candidates(query, candidates, top_k=5)
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    assert len(top) == 5
    assert elapsed_ms < 80.0, f"Too slow: {elapsed_ms:.1f}ms (budget: 80ms)"
""",
        ),
    ),
)

_MISSING_VALUE_IMPUTER = StarterTemplate(
    slug="missing_value_imputer",
    name="Missing-Value Imputation Component",
    category="feature_implementation",
    domain="pandas",
    topic_slugs=("pandas_etl", "data_structures"),
    description="Implement a stateful missing-value imputer with fit/transform separation.",
    run_instructions="pytest -v",
    relevant_files=("etl/imputer.py", "etl/schema.py", "tests/test_imputer.py"),
    files=(
        TemplateFile(
            rel_path="README.md",
            content="""# Feature Imputer Component

## Context
Our ETL pipeline receives tabular feature dictionaries with missing values (`None` or `NaN`).
You need to implement `TabularImputer` so training statistics are learned in `fit()` and applied in `transform()`.

## Acceptance Criteria
1. Support `"mean"` and `"median"` strategies for numeric columns.
2. Ignore `None` and `float('nan')` when computing column statistics.
3. Raise `RuntimeError` if `transform()` is called before `fit()`.
4. Never mutate the input list/dicts in place.
""",
        ),
        TemplateFile(rel_path="requirements.txt", content="pytest>=8.0.0\n"),
        TemplateFile(rel_path="etl/__init__.py", content=""),
        TemplateFile(
            rel_path="etl/schema.py",
            content="""\"\"\"Schema helpers for ETL records.\"\"\"

from __future__ import annotations

import math


def is_missing(value: float | None) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))
""",
        ),
        TemplateFile(
            rel_path="etl/imputer.py",
            content="""\"\"\"Stateful missing-value imputer for tabular feature records.\"\"\"

from __future__ import annotations

from etl.schema import is_missing


class TabularImputer:
    \"\"\"Learn column fill values during fit() and impute missing entries in transform().\"\"\"

    def __init__(self, strategy: str = "mean") -> None:
        if strategy not in {"mean", "median"}:
            raise ValueError(f"Unsupported strategy: {strategy}")
        self.strategy = strategy
        self.fill_values_: dict[str, float] = {}
        self._fitted = False

    def fit(self, records: list[dict[str, float | None]]) -> "TabularImputer":
        raise NotImplementedError("TODO: Implement fit() to compute mean/median per column.")

    def transform(self, records: list[dict[str, float | None]]) -> list[dict[str, float]]:
        raise NotImplementedError("TODO: Implement transform() without mutating input records.")
""",
        ),
        TemplateFile(rel_path="tests/__init__.py", content=""),
        TemplateFile(
            rel_path="tests/test_imputer.py",
            content="""from __future__ import annotations

import math
import pytest

from etl.imputer import TabularImputer


def test_transform_before_fit_raises() -> None:
    imputer = TabularImputer()
    with pytest.raises(RuntimeError):
        imputer.transform([{"a": 1.0}])


def test_mean_imputation_and_no_mutation() -> None:
    train = [{"age": 20.0, "income": 100.0}, {"age": None, "income": 200.0}, {"age": 40.0, "income": float("nan")}]
    imputer = TabularImputer(strategy="mean").fit(train)
    out = imputer.transform(train)

    assert out[1]["age"] == pytest.approx(30.0)
    assert out[2]["income"] == pytest.approx(150.0)
    assert train[1]["age"] is None
    assert math.isnan(float(train[2]["income"]))


def test_median_imputation() -> None:
    train = [{"x": 10.0}, {"x": 100.0}, {"x": 20.0}, {"x": None}]
    imputer = TabularImputer(strategy="median").fit(train)
    out = imputer.transform([{"x": None}])
    assert out[0]["x"] == pytest.approx(20.0)
""",
        ),
    ),
)

_PYTHON_ETL_TESTING = StarterTemplate(
    slug="python_etl_testing",
    name="Order Telemetry Validator",
    category="testing",
    domain="python",
    topic_slugs=("python_fundamentals", "oop_design"),
    description="Fix edge-case validation bugs in a Python order telemetry parser.",
    run_instructions="pytest -v",
    relevant_files=("validator/parser.py", "tests/test_validator.py"),
    files=(
        TemplateFile(
            rel_path="README.md",
            content="""# Order Telemetry Validator

## Context
Malformed telemetry payloads are slipping past `parse_order_event` and crashing downstream analytics.

## Acceptance Criteria
1. Reject negative or zero `amount` values with `ValueError`.
2. Normalize `currency` to uppercase 3-letter ISO codes and reject invalid lengths.
3. All tests in `tests/test_validator.py` pass.
""",
        ),
        TemplateFile(rel_path="requirements.txt", content="pytest>=8.0.0\n"),
        TemplateFile(rel_path="validator/__init__.py", content=""),
        TemplateFile(
            rel_path="validator/parser.py",
            content="""\"\"\"Order telemetry event parser and validator.\"\"\"

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OrderEvent:
    order_id: str
    amount: float
    currency: str


def parse_order_event(raw: dict[str, object]) -> OrderEvent:
    order_id = str(raw.get("order_id", "")).strip()
    if not order_id:
        raise ValueError("order_id is required")

    amount = float(raw["amount"])  # type: ignore[arg-type]
    # BUG: allows <= 0 amounts and unnormalized/invalid currency codes
    currency = str(raw.get("currency", ""))
    return OrderEvent(order_id=order_id, amount=amount, currency=currency)
""",
        ),
        TemplateFile(rel_path="tests/__init__.py", content=""),
        TemplateFile(
            rel_path="tests/test_validator.py",
            content="""from __future__ import annotations

import pytest

from validator.parser import parse_order_event


def test_valid_order_normalizes_currency() -> None:
    ev = parse_order_event({"order_id": "ORD-1", "amount": 49.5, "currency": "usd"})
    assert ev.currency == "USD"
    assert ev.amount == 49.5


@pytest.mark.parametrize("bad_amount", [0, -10.5])
def test_rejects_non_positive_amount(bad_amount: float) -> None:
    with pytest.raises(ValueError):
        parse_order_event({"order_id": "ORD-2", "amount": bad_amount, "currency": "USD"})


def test_rejects_invalid_currency() -> None:
    with pytest.raises(ValueError):
        parse_order_event({"order_id": "ORD-3", "amount": 10.0, "currency": "US"})
""",
        ),
    ),
)

_PYTORCH_TRAINING_BUG = StarterTemplate(
    slug="pytorch_training_bug",
    name="Neural Training Loop Debugging",
    category="deep_learning",
    domain="pytorch",
    topic_slugs=("pytorch_basics", "neural_networks", "training_optimization"),
    description="Debug gradient accumulation and eval-mode bugs in a neural training loop.",
    run_instructions="pytest -v",
    relevant_files=("trainer/loop.py", "tests/test_trainer.py"),
    files=(
        TemplateFile(
            rel_path="README.md",
            content="""# Neural Training Loop

## Context
Training loss is oscillating wildly and evaluation outputs are non-deterministic.

## Acceptance Criteria
1. Clear accumulated gradients before each backward pass.
2. Switch the model to `eval()` mode during evaluation and restore `train()` mode afterward.
3. All tests in `tests/test_trainer.py` pass.
""",
        ),
        TemplateFile(rel_path="requirements.txt", content="pytest>=8.0.0\n"),
        TemplateFile(rel_path="trainer/__init__.py", content=""),
        TemplateFile(
            rel_path="trainer/loop.py",
            content="""\"\"\"Lightweight neural training & evaluation loop.\"\"\"

from __future__ import annotations


def train_one_epoch(model, optimizer, batches: list[tuple[float, float]]) -> list[float]:
    \"\"\"Run one epoch of gradient descent and return per-batch losses.\"\"\"
    model.train()
    losses: list[float] = []
    for x, target in batches:
        # BUG: Missing optimizer.zero_grad() causes gradients to accumulate across batches!
        pred = model.forward(x)
        loss = (pred - target) ** 2
        model.backward(2.0 * (pred - target))
        optimizer.step()
        losses.append(loss)
    return losses


def evaluate(model, batches: list[tuple[float, float]]) -> float:
    \"\"\"Compute mean squared error on validation batches.\"\"\"
    # BUG: Model is not switched to eval() mode during validation!
    total = 0.0
    for x, target in batches:
        pred = model.forward(x)
        total += (pred - target) ** 2
    return total / max(len(batches), 1)
""",
        ),
        TemplateFile(rel_path="tests/__init__.py", content=""),
        TemplateFile(
            rel_path="tests/test_trainer.py",
            content="""from __future__ import annotations

from trainer.loop import evaluate, train_one_epoch


class DummyModel:
    def __init__(self) -> None:
        self.training = True
        self.grad = 0.0
        self.weight = 1.0

    def train(self) -> None:
        self.training = True

    def eval(self) -> None:
        self.training = False

    def forward(self, x: float) -> float:
        noise = 0.5 if self.training else 0.0
        return self.weight * x + noise

    def backward(self, grad_out: float) -> None:
        self.grad += grad_out


class DummyOptimizer:
    def __init__(self, model: DummyModel, lr: float = 0.1) -> None:
        self.model = model
        self.lr = lr
        self.zero_grad_calls = 0

    def zero_grad(self) -> None:
        self.model.grad = 0.0
        self.zero_grad_calls += 1

    def step(self) -> None:
        self.model.weight -= self.lr * self.model.grad


def test_train_one_epoch_zeros_gradients() -> None:
    model = DummyModel()
    opt = DummyOptimizer(model)
    batches = [(1.0, 2.0), (1.0, 2.0), (1.0, 2.0)]
    train_one_epoch(model, opt, batches)
    assert opt.zero_grad_calls == 3


def test_evaluate_uses_eval_mode() -> None:
    model = DummyModel()
    model.weight = 2.0
    mse = evaluate(model, [(1.0, 2.0)])
    assert mse == 0.0
    assert model.training is False
""",
        ),
    ),
)

_RAG_CHUNKING_EVAL = StarterTemplate(
    slug="rag_chunking_eval",
    name="RAG Document Chunker",
    category="applied_ai",
    domain="rag",
    topic_slugs=("llm_rag_systems",),
    description="Improve naive character chunking to preserve word boundaries and overlap.",
    run_instructions="pytest -v",
    relevant_files=("rag/chunker.py", "tests/test_chunker.py"),
    files=(
        TemplateFile(
            rel_path="README.md",
            content="""# RAG Document Chunker

## Context
Our retrieval quality is degraded because `chunk_text` slices words in half and has no overlap between chunks.

## Acceptance Criteria
1. Chunk text on word boundaries up to `max_words` words per chunk.
2. Support `overlap_words` between consecutive chunks.
3. Validate `0 <= overlap_words < max_words`.
4. All tests in `tests/test_chunker.py` pass.
""",
        ),
        TemplateFile(rel_path="requirements.txt", content="pytest>=8.0.0\n"),
        TemplateFile(rel_path="rag/__init__.py", content=""),
        TemplateFile(
            rel_path="rag/chunker.py",
            content="""\"\"\"Text chunking utilities for RAG ingestion.\"\"\"

from __future__ import annotations


def chunk_text(text: str, max_words: int = 50, overlap_words: int = 10) -> list[str]:
    \"\"\"Split text into overlapping word-boundary chunks.\"\"\"
    # BUG: Naive character slicing ignores word boundaries and overlap_words!
    if not text.strip():
        return []
    step = max(max_words * 5, 1)
    return [text[i : i + step].strip() for i in range(0, len(text), step)]
""",
        ),
        TemplateFile(rel_path="tests/__init__.py", content=""),
        TemplateFile(
            rel_path="tests/test_chunker.py",
            content="""from __future__ import annotations

import pytest

from rag.chunker import chunk_text


def test_word_boundary_chunking_with_overlap() -> None:
    words = [f"w{i}" for i in range(10)]
    chunks = chunk_text(" ".join(words), max_words=4, overlap_words=1)
    assert chunks == [
        "w0 w1 w2 w3",
        "w3 w4 w5 w6",
        "w6 w7 w8 w9",
        "w9",
    ] or chunks == [
        "w0 w1 w2 w3",
        "w3 w4 w5 w6",
        "w6 w7 w8 w9",
    ]


def test_invalid_overlap_raises() -> None:
    with pytest.raises(ValueError):
        chunk_text("hello world", max_words=4, overlap_words=4)
""",
        ),
    ),
)

STARTER_TEMPLATES: dict[str, StarterTemplate] = {
    tpl.slug: tpl
    for tpl in (
        _DATA_LEAKAGE_CHURN,
        _SLOW_INFERENCE_PIPELINE,
        _MISSING_VALUE_IMPUTER,
        _PYTHON_ETL_TESTING,
        _PYTORCH_TRAINING_BUG,
        _RAG_CHUNKING_EVAL,
    )
}

# Validate all built-in templates at import time
for _tpl in STARTER_TEMPLATES.values():
    validate_project_files(_tpl.files)


def list_templates() -> list[StarterTemplate]:
    """Return all registered starter templates."""
    return list(STARTER_TEMPLATES.values())


def get_template(slug: str) -> StarterTemplate | None:
    """Lookup a starter template by slug."""
    return STARTER_TEMPLATES.get(slug)


def select_template_for_task(
    *,
    topic_slug: str | None = None,
    technical_domain: str | None = None,
    assignment_category: str | None = None,
) -> StarterTemplate:
    """Deterministically select the best matching starter template for a task."""
    if topic_slug:
        for tpl in STARTER_TEMPLATES.values():
            if topic_slug in tpl.topic_slugs:
                return tpl
    if technical_domain:
        for tpl in STARTER_TEMPLATES.values():
            if tpl.domain == technical_domain:
                return tpl
    if assignment_category:
        for tpl in STARTER_TEMPLATES.values():
            if tpl.category == assignment_category:
                return tpl
    return _DATA_LEAKAGE_CHURN
