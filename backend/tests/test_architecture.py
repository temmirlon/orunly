"""Hexagonal boundary test: domain must never import outer layers or frameworks."""

import ast
from pathlib import Path

FORBIDDEN_PREFIXES = (
    "fastapi",
    "sqlalchemy",
    "httpx",
    "pydantic",
    "shapely",
    "orunly.api",
    "orunly.geo",
    "orunly.ingestion",
    "orunly.ai",
)


def test_domain_has_no_outer_imports() -> None:
    domain_dir = Path(__file__).resolve().parents[1] / "src" / "orunly" / "domain"
    for py_file in domain_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(FORBIDDEN_PREFIXES), (
                        f"{py_file.name} imports forbidden module {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(FORBIDDEN_PREFIXES), (
                    f"{py_file.name} imports from forbidden module {node.module}"
                )
