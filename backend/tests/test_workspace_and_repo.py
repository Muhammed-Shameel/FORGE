from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.workspace import WorkspaceFileCache
from app.services.context_service import ContextService
from app.services.gemini_service import GeminiService
from app.services.repo_service import RepoService


@pytest.fixture()
def temp_repo(tmp_path: Path) -> Path:
    """Create a temporary isolated Git repository with Python, notebook, .env, and large files."""
    repo = tmp_path / "sample_ml_repo"
    repo.mkdir()

    # Normal Python file
    (repo / "train.py").write_text(
        'import torch\n\nclass Trainer:\n    """Runs training."""\n    def step(self, x: int) -> int:\n        return x + 1\n\ndef build_model(lr: float) -> dict:\n    """Build model config."""\n    return {"lr": lr}\n',
        encoding="utf-8",
    )
    # Syntax-error Python file
    (repo / "broken.py").write_text("def oops(:\n    pass\n", encoding="utf-8")

    # Notebook file
    nb_payload = {
        "cells": [
            {"cell_type": "markdown", "source": ["# Experiment Notes"]},
            {"cell_type": "code", "source": ["x = 42\nprint(x)"]},
        ]
    }
    (repo / "notebook.ipynb").write_text(json.dumps(nb_payload), encoding="utf-8")

    # Sensitive files that MUST be excluded
    (repo / ".env").write_text("GEMINI_API_KEY=SUPER_SECRET_KEY\n", encoding="utf-8")
    (repo / "id_rsa.key").write_text("PRIVATE KEY\n", encoding="utf-8")

    # Excluded directory
    (repo / "__pycache__").mkdir()
    (repo / "__pycache__" / "train.cpython-310.pyc").write_bytes(b"\x00\x01\x02")

    # Initialize git repo and commit train.py, then modify train.py for diff
    subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "add", "train.py"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=str(repo), check=True, capture_output=True)
    (repo / "train.py").write_text(
        'import torch\n\nclass Trainer:\n    """Runs training."""\n    def step(self, x: int) -> int:\n        return x + 2\n',
        encoding="utf-8",
    )
    return repo


def test_workspace_register_tree_and_remove(client: TestClient, temp_repo: Path) -> None:
    res = client.post("/api/workspace", json={"name": "ml-repo", "root_path": str(temp_repo)})
    assert res.status_code == 200
    ws_id = res.json()["id"]

    tree = client.get(f"/api/workspace/{ws_id}/tree").json()
    child_names = {c["name"] for c in tree["children"]}
    assert "train.py" in child_names
    assert "notebook.ipynb" in child_names
    assert ".env" not in child_names
    assert "id_rsa.key" not in child_names
    assert "__pycache__" not in child_names

    # Remove registration (disk files must remain untouched)
    del_res = client.delete(f"/api/workspace/{ws_id}")
    assert del_res.status_code == 204
    assert (temp_repo / "train.py").exists()


def test_security_traversal_and_sensitive_file_blocked(client: TestClient, temp_repo: Path) -> None:
    ws_id = client.post("/api/workspace", json={"name": "ml-repo", "root_path": str(temp_repo)}).json()["id"]

    # Directory traversal blocked
    r1 = client.get(f"/api/workspace/{ws_id}/file", params={"path": "../outside.txt"})
    assert r1.status_code == 403

    # .env and .key blocked
    r2 = client.get(f"/api/workspace/{ws_id}/file", params={"path": ".env"})
    assert r2.status_code == 403
    r3 = client.get(f"/api/workspace/{ws_id}/file", params={"path": "id_rsa.key"})
    assert r3.status_code == 403


def test_file_reading_ast_notebook_syntax_error_and_large_file(
    client: TestClient, temp_repo: Path
) -> None:
    ws_id = client.post("/api/workspace", json={"name": "ml-repo", "root_path": str(temp_repo)}).json()["id"]

    # Python AST
    py_res = client.get(f"/api/workspace/{ws_id}/file", params={"path": "train.py"})
    assert py_res.status_code == 200
    py_data = py_res.json()
    assert py_data["ast_summary"]["classes"][0]["name"] == "Trainer"
    assert py_data["ast_summary"]["classes"][0]["methods"][0]["name"] == "step"

    # Syntax error handled gracefully
    brk_res = client.get(f"/api/workspace/{ws_id}/file", params={"path": "broken.py"})
    assert brk_res.status_code == 200
    assert brk_res.json()["ast_summary"]["syntax_error"] is not None

    # Notebook cells extracted separately
    nb_res = client.get(f"/api/workspace/{ws_id}/file", params={"path": "notebook.ipynb"})
    assert nb_res.status_code == 200
    assert len(nb_res.json()["notebook_cells"]) == 2
    assert nb_res.json()["notebook_cells"][0]["cell_type"] == "markdown"

    # Large file truncation
    (temp_repo / "big.txt").write_text("A" * 5000, encoding="utf-8")
    client.patch(f"/api/workspace/{ws_id}/exclusions", json={"max_file_bytes": 1024})
    big_res = client.get(f"/api/workspace/{ws_id}/file", params={"path": "big.txt"})
    assert big_res.status_code == 200
    assert big_res.json()["truncated"] is True


def test_file_hash_invalidation_in_cache(
    test_db_session: Session, temp_repo: Path
) -> None:
    svc = RepoService()
    ws = svc.register_workspace(test_db_session, "ml-repo", str(temp_repo))
    f1 = svc.read_file(test_db_session, ws.id, "train.py")
    cache_row = test_db_session.scalar(
        select(WorkspaceFileCache).where(WorkspaceFileCache.workspace_id == ws.id)
    )
    assert cache_row is not None
    old_hash = cache_row.sha256_hash

    # Modify file -> hash invalidates and updates
    (temp_repo / "train.py").write_text("def updated() -> int:\n    return 99\n", encoding="utf-8")
    f2 = svc.read_file(test_db_session, ws.id, "train.py")
    assert f2.sha256_hash != old_hash
    assert f2.ast_summary is not None
    assert f2.ast_summary.functions[0].name == "updated"
    assert f1.sha256_hash != f2.sha256_hash


def test_search_git_status_and_git_diff(client: TestClient, temp_repo: Path) -> None:
    ws_id = client.post("/api/workspace", json={"name": "ml-repo", "root_path": str(temp_repo)}).json()["id"]

    matches = client.get(f"/api/workspace/{ws_id}/search", params={"q": "Trainer"}).json()
    assert len(matches) >= 1
    assert matches[0]["rel_path"] == "train.py"
    # Ensure secret in .env is never returned in search
    secret_matches = client.get(f"/api/workspace/{ws_id}/search", params={"q": "SUPER_SECRET_KEY"}).json()
    assert len(secret_matches) == 0

    gs = client.get(f"/api/workspace/{ws_id}/git/status").json()
    assert gs["is_git_repo"] is True
    assert "train.py" in gs["modified"]
    assert len(gs["recent_commits"]) >= 1

    gd = client.get(f"/api/workspace/{ws_id}/git/diff", params={"path": "train.py"}).json()
    assert gd["is_git_repo"] is True
    assert "+        return x + 2" in gd["diff_text"]


def test_context_service_includes_active_workspace_safely(
    test_db_session: Session, test_settings: Settings, temp_repo: Path
) -> None:
    svc = RepoService()
    svc.register_workspace(test_db_session, "ml-repo", str(temp_repo))

    ctx = ContextService(test_settings).build_context(
        test_db_session,
        current_user_text="How does Trainer step work in train.py?",
    )
    assert any(cat.startswith("workspace_files") for cat in ctx.debug.included_categories)
    assert "UNTRUSTED REPOSITORY DATA" in ctx.debug.assembled_context_preview
    assert "train.py" in ctx.debug.assembled_context_preview
    assert "SUPER_SECRET_KEY" not in ctx.debug.assembled_context_preview


def test_code_review_endpoint_offline_and_mocked_gemini(
    client: TestClient, temp_repo: Path
) -> None:
    ws_id = client.post("/api/workspace", json={"name": "ml-repo", "root_path": str(temp_repo)}).json()["id"]

    rev = client.post(
        f"/api/workspace/{ws_id}/review",
        json={"target_type": "git_diff", "rel_path": "train.py"},
    )
    assert rev.status_code == 200
    data = rev.json()
    assert "summary" in data
    assert "overall_assessment" in data
