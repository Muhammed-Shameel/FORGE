from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from app.core.config import get_settings
from app.services.vscode_service import open_workspace_in_vscode


def test_start_working_creates_starter_repo_and_preserves_learner_edits(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("FORGE_WORKSPACE_DIR", str(tmp_path / "FORGE_WORKSPACE"))
    get_settings.cache_clear()

    tasks = client.get("/api/tasks").json()
    task = next(t for t in tasks if t["ticket_key"] == "FORGE-101")
    assert task["next_action"]["stage_key"] == "assignment"

    # Start working (without launching real VS Code)
    res = client.post(f"/api/tasks/{task['id']}/start-working?open_vscode=false")
    assert res.status_code == 200, res.text
    body = res.json()
    ws_id = body["workspace_id"]
    ws_path = Path(body["workspace_path"])
    assert ws_path.exists()
    assert (ws_path / "etl" / "imputer.py").exists()
    assert (ws_path / "tests" / "test_imputer.py").exists()
    assert body["task"]["status"] == "In Progress"
    assert body["task"]["next_action"]["stage_key"] == "investigation"

    # Save learner edit via API
    custom_marker = "# learner custom edit\n"
    read_res = client.get(f"/api/workspace/{ws_id}/file?path=etl/imputer.py")
    assert read_res.status_code == 200
    original = read_res.json()["content"]

    save_res = client.put(
        f"/api/workspace/{ws_id}/file",
        json={"path": "etl/imputer.py", "content": custom_marker + original},
    )
    assert save_res.status_code == 200, save_res.text

    # Re-calling start-working MUST preserve learner modifications
    res2 = client.post(f"/api/tasks/{task['id']}/start-working?open_vscode=false")
    assert res2.status_code == 200
    assert (ws_path / "etl" / "imputer.py").read_text(encoding="utf-8").startswith(custom_marker)

    # Git diff reflects the learner's edit
    diff_res = client.get(f"/api/workspace/{ws_id}/git/diff")
    assert diff_res.status_code == 200
    assert "learner custom edit" in diff_res.json()["diff_text"]


def test_file_write_security_blocks_traversal_env_and_readonly(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("FORGE_WORKSPACE_DIR", str(tmp_path / "FORGE_WORKSPACE"))
    get_settings.cache_clear()

    tasks = client.get("/api/tasks").json()
    task = tasks[0]
    ws_id = client.post(f"/api/tasks/{task['id']}/start-working?open_vscode=false").json()["workspace_id"]

    # Path traversal blocked
    r1 = client.put(
        f"/api/workspace/{ws_id}/file",
        json={"path": "../evil.py", "content": "print(1)"},
    )
    assert r1.status_code == 403

    # .env blocked
    r2 = client.put(
        f"/api/workspace/{ws_id}/file",
        json={"path": ".env", "content": "SECRET=123"},
    )
    assert r2.status_code == 403

    # .forge_project.json read-only
    r3 = client.put(
        f"/api/workspace/{ws_id}/file",
        json={"path": ".forge_project.json", "content": "{}"},
    )
    assert r3.status_code == 403


def test_vscode_status_config_and_safe_open(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("FORGE_WORKSPACE_DIR", str(tmp_path / "FORGE_WORKSPACE"))
    get_settings.cache_clear()

    st = client.get("/api/workspace/vscode/status")
    assert st.status_code == 200
    assert "available" in st.json()

    # Invalid executable path rejected
    bad_cfg = client.put(
        "/api/workspace/vscode/config",
        json={"executable_path": "C:/Windows/System32/cmd.exe"},
    )
    assert bad_cfg.status_code == 400

    # Valid mock Code.exe accepted
    fake_code = tmp_path / "Code.exe"
    fake_code.write_text("stub", encoding="utf-8")
    good_cfg = client.put(
        "/api/workspace/vscode/config",
        json={"executable_path": str(fake_code)},
    )
    assert good_cfg.status_code == 200
    assert good_cfg.json()["available"] is True

    # Open registered workspace with mocked Popen
    tasks = client.get("/api/tasks").json()
    task = tasks[0]
    ws_id = client.post(f"/api/tasks/{task['id']}/start-working?open_vscode=false").json()["workspace_id"]
    with patch("app.services.vscode_service.subprocess.Popen") as mock_popen:
        open_res = client.post(f"/api/workspace/{ws_id}/open-vscode")
        assert open_res.status_code == 200
        assert open_res.json()["opened"] is True
        mock_popen.assert_called_once()


def test_run_workspace_tests_and_next_action_progression(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("FORGE_WORKSPACE_DIR", str(tmp_path / "FORGE_WORKSPACE"))
    get_settings.cache_clear()

    tasks = client.get("/api/tasks").json()
    task = next(t for t in tasks if t["ticket_key"] == "FORGE-101")

    start_res = client.post(f"/api/tasks/{task['id']}/start-working?open_vscode=false").json()
    ws_id = start_res["workspace_id"]

    # Record investigation -> next action moves to planning
    inv_res = client.post(
        f"/api/tasks/{task['id']}/investigation",
        json={"investigation_notes": "Inspected etl/imputer.py; fit and transform raise NotImplementedError."},
    )
    assert inv_res.status_code == 200
    assert inv_res.json()["next_action"]["stage_key"] == "planning"

    # Submit plan -> next action moves to implementation
    plan_res = client.post(
        f"/api/tasks/{task['id']}/plan",
        json={
            "investigation_notes": "Inspected etl/imputer.py",
            "problem_understanding": "TabularImputer needs stateful fit/transform without mutating inputs.",
            "likely_cause": "Methods are currently unimplemented.",
            "files_to_modify": ["etl/imputer.py"],
            "proposed_solution": "Compute mean/median in fit() ignoring None/NaN, return copied dicts in transform().",
            "potential_risks": "All-NaN columns.",
            "testing_plan": "Run pytest -v in workspace.",
        },
    )
    assert plan_res.status_code == 200
    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert detail["task"]["next_action"]["stage_key"] == "implementation"

    # Run tests before fixing -> fails, next action moves to testing
    fail_run = client.post(f"/api/tasks/{task['id']}/run-tests")
    assert fail_run.status_code == 200
    assert fail_run.json()["test_run"]["passed"] is False
    detail2 = client.get(f"/api/tasks/{task['id']}").json()
    assert detail2["task"]["next_action"]["stage_key"] == "testing"

    # Implement working TabularImputer in etl/imputer.py
    solution_code = '''from __future__ import annotations

import statistics
from etl.schema import is_missing


class TabularImputer:
    def __init__(self, strategy: str = "mean") -> None:
        if strategy not in {"mean", "median"}:
            raise ValueError(f"Unsupported strategy: {strategy}")
        self.strategy = strategy
        self.fill_values_: dict[str, float] = {}
        self._fitted = False

    def fit(self, records: list[dict[str, float | None]]) -> "TabularImputer":
        cols: dict[str, list[float]] = {}
        for rec in records:
            for k, v in rec.items():
                if not is_missing(v):
                    cols.setdefault(k, []).append(float(v))  # type: ignore[arg-type]
        self.fill_values_ = {}
        for k, vals in cols.items():
            if not vals:
                self.fill_values_[k] = 0.0
            elif self.strategy == "mean":
                self.fill_values_[k] = sum(vals) / len(vals)
            else:
                self.fill_values_[k] = float(statistics.median(vals))
        self._fitted = True
        return self

    def transform(self, records: list[dict[str, float | None]]) -> list[dict[str, float]]:
        if not self._fitted:
            raise RuntimeError("Imputer must be fitted before transform.")
        out: list[dict[str, float]] = []
        for rec in records:
            new_rec: dict[str, float] = {}
            for k, v in rec.items():
                new_rec[k] = self.fill_values_.get(k, 0.0) if is_missing(v) else float(v)  # type: ignore[arg-type]
            out.append(new_rec)
        return out
'''
    save_res = client.put(
        f"/api/workspace/{ws_id}/file",
        json={"path": "etl/imputer.py", "content": solution_code},
    )
    assert save_res.status_code == 200

    # Re-run tests -> passes, next action moves to review!
    pass_run = client.post(f"/api/tasks/{task['id']}/run-tests")
    assert pass_run.status_code == 200
    assert pass_run.json()["test_run"]["passed"] is True
    detail3 = client.get(f"/api/tasks/{task['id']}").json()
    assert detail3["task"]["next_action"]["stage_key"] == "review"
