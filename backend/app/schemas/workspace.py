from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class WorkspaceRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    root_path: str = Field(..., min_length=1, max_length=512)


class WorkspaceExclusionsUpdate(BaseModel):
    excluded_dirs: list[str] | None = None
    excluded_patterns: list[str] | None = None
    max_file_bytes: int | None = Field(default=None, ge=1024, le=5_000_000)


class WorkspaceOut(BaseModel):
    id: int
    name: str
    root_path: str
    is_active: bool
    excluded_dirs: list[str]
    excluded_patterns: list[str]
    max_file_bytes: int
    last_indexed_at: datetime | None = None
    created_at: datetime


class TreeNodeOut(BaseModel):
    name: str
    rel_path: str
    is_dir: bool
    size_bytes: int | None = None
    children: list[TreeNodeOut] = Field(default_factory=list)


class NotebookCellOut(BaseModel):
    cell_type: str
    source: str


class AstFunctionOut(BaseModel):
    name: str
    args: list[str]
    return_annotation: str | None = None
    docstring: str | None = None
    line_start: int
    line_end: int


class AstClassOut(BaseModel):
    name: str
    bases: list[str]
    docstring: str | None = None
    methods: list[AstFunctionOut]
    line_start: int
    line_end: int


class PythonAstSummary(BaseModel):
    imports: list[str] = Field(default_factory=list)
    functions: list[AstFunctionOut] = Field(default_factory=list)
    classes: list[AstClassOut] = Field(default_factory=list)
    syntax_error: str | None = None


class FileContentOut(BaseModel):
    rel_path: str
    language: str
    size_bytes: int
    sha256_hash: str
    total_lines: int
    truncated: bool = False
    content: str
    notebook_cells: list[NotebookCellOut] = Field(default_factory=list)
    ast_summary: PythonAstSummary | None = None


class SearchMatchOut(BaseModel):
    rel_path: str
    line_number: int
    line_text: str
    context_before: list[str] = Field(default_factory=list)
    context_after: list[str] = Field(default_factory=list)


class GitStatusOut(BaseModel):
    is_git_repo: bool
    branch: str | None = None
    staged: list[str] = Field(default_factory=list)
    modified: list[str] = Field(default_factory=list)
    untracked: list[str] = Field(default_factory=list)
    recent_commits: list[str] = Field(default_factory=list)


class GitDiffOut(BaseModel):
    is_git_repo: bool
    rel_path: str | None = None
    diff_text: str


class CodeReviewRequest(BaseModel):
    target_type: Literal["file", "selection", "git_diff"] = "file"
    rel_path: str | None = None
    code_snippet: str | None = Field(default=None, max_length=15000)
    focus_question: str = Field(default="", max_length=1000)


class CodeReviewIssue(BaseModel):
    severity: Literal["confirmed_defect", "potential_concern", "style"]
    location: str
    description: str
    why_it_matters: str


class CodeReviewOut(BaseModel):
    summary: str
    positive_observations: list[str] = Field(default_factory=list)
    issues: list[CodeReviewIssue] = Field(default_factory=list)
    suggested_improvements: list[str] = Field(default_factory=list)
    questions_for_learner: list[str] = Field(default_factory=list)
    overall_assessment: str


class FileSaveRequest(BaseModel):
    path: str = Field(..., min_length=1)
    content: str


class VSCodeStatusOut(BaseModel):
    available: bool
    executable_path: str | None = None
    configured_path: str = ""
    source: str
    message: str


class VSCodeConfigRequest(BaseModel):
    executable_path: str = Field(default="", max_length=512)


class VSCodeOpenOut(BaseModel):
    opened: bool
    workspace_path: str
    executable_path: str | None = None
    message: str

