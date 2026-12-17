from __future__ import annotations

import ast
import fnmatch
from dataclasses import dataclass, field
from pathlib import PurePosixPath

MAX_TEMPLATE_FILE_BYTES = 512 * 1024

FORBIDDEN_TEMPLATE_PATTERNS = [
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*credentials*",
    "*secret*",
]


class TemplateValidationError(ValueError):
    """Raised when a starter project specification fails safety or syntax checks."""


@dataclass(frozen=True)
class TemplateFile:
    """Single file inside a starter project template."""

    rel_path: str
    content: str


@dataclass(frozen=True)
class StarterTemplate:
    """Modular starter codebase specification for an engineering assignment."""

    slug: str
    name: str
    category: str
    domain: str
    topic_slugs: tuple[str, ...]
    description: str
    run_instructions: str
    relevant_files: tuple[str, ...]
    files: tuple[TemplateFile, ...] = field(default_factory=tuple)


def validate_project_files(files: list[TemplateFile] | tuple[TemplateFile, ...]) -> None:
    """Validate starter project files for path safety, size limits, secrets, and Python syntax."""
    if not files:
        raise TemplateValidationError("Starter project must contain at least one file.")

    seen_paths: set[str] = set()
    for tf in files:
        raw_path = tf.rel_path.strip().replace("\\", "/")
        if not raw_path or raw_path.startswith("/") or ":" in raw_path:
            raise TemplateValidationError(f"Invalid relative path: {tf.rel_path}")

        posix = PurePosixPath(raw_path)
        if ".." in posix.parts or any(part == "" for part in posix.parts):
            raise TemplateValidationError(f"Path traversal not allowed in template: {tf.rel_path}")

        if raw_path in seen_paths:
            raise TemplateValidationError(f"Duplicate file path in template: {raw_path}")
        seen_paths.add(raw_path)

        lower_name = posix.name.lower()
        for pat in FORBIDDEN_TEMPLATE_PATTERNS:
            if fnmatch.fnmatch(lower_name, pat):
                raise TemplateValidationError(f"Forbidden sensitive filename in template: {raw_path}")

        encoded = tf.content.encode("utf-8")
        if len(encoded) > MAX_TEMPLATE_FILE_BYTES:
            raise TemplateValidationError(f"Template file exceeds size limit: {raw_path}")

        if posix.suffix.lower() == ".py":
            try:
                ast.parse(tf.content, filename=raw_path)
            except SyntaxError as exc:
                raise TemplateValidationError(
                    f"Python syntax error in template file {raw_path}:{exc.lineno}: {exc.msg}"
                ) from exc
