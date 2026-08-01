"""Conservative Python entry-point heuristics."""

from __future__ import annotations

import ast
from pathlib import PurePosixPath

_CONVENTIONAL_NAMES = frozenset({"main.py", "app.py", "manage.py", "cli.py", "__main__.py"})


def _is_main_guard(node: ast.If) -> bool:
    test = node.test
    if not isinstance(test, ast.Compare) or len(test.ops) != 1 or len(test.comparators) != 1:
        return False
    if not isinstance(test.ops[0], ast.Eq):
        return False
    left, right = test.left, test.comparators[0]
    return (
        isinstance(left, ast.Name)
        and left.id == "__name__"
        and isinstance(right, ast.Constant)
        and right.value == "__main__"
    ) or (
        isinstance(right, ast.Name)
        and right.id == "__name__"
        and isinstance(left, ast.Constant)
        and left.value == "__main__"
    )


def _call_name(node: ast.Call) -> str | None:
    function = node.func
    if isinstance(function, ast.Name):
        return function.id
    if isinstance(function, ast.Attribute):
        return function.attr
    return None


def _console_target_paths(console_scripts: tuple[str, ...]) -> set[str]:
    paths: set[str] = set()
    for target in console_scripts:
        module = target.split(":", maxsplit=1)[0].strip()
        allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_."
        if not module or any(character not in allowed for character in module):
            continue
        base = module.replace(".", "/")
        paths.add(f"{base}.py")
        paths.add(f"{base}/__init__.py")
    return paths


def detect_entry_point(
    *,
    file_path: str,
    tree: ast.Module | None,
    console_scripts: tuple[str, ...],
) -> tuple[bool, str | None]:
    """Return whether a Python file is a likely entry point and why."""

    reasons: list[str] = []
    if PurePosixPath(file_path).name in _CONVENTIONAL_NAMES:
        reasons.append(f"conventional entry-point filename: {PurePosixPath(file_path).name}")
    if file_path in _console_target_paths(console_scripts):
        reasons.append("referenced by a package console script")

    if tree is not None:
        if any(isinstance(node, ast.If) and _is_main_guard(node) for node in tree.body):
            reasons.append("contains an if __name__ == '__main__' guard")
        constructors: set[str] = set()
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                value = node.value
                if isinstance(value, ast.Call):
                    name = _call_name(value)
                    if name in {"FastAPI", "Flask", "Typer"}:
                        constructors.add(name)
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                name = _call_name(node.value)
                if name in {"group", "command"}:
                    constructors.add("Click command registration")
        for constructor in sorted(constructors):
            reasons.append(f"constructs {constructor}")

    if not reasons:
        return False, None
    return True, "; ".join(dict.fromkeys(reasons))
