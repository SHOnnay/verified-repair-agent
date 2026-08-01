"""Python AST parsing and symbol extraction."""

from __future__ import annotations

import ast
from dataclasses import dataclass

from verirepo.models import SymbolRecord


@dataclass(frozen=True, slots=True)
class ParsedPython:
    """A successfully parsed Python source unit."""

    tree: ast.Module
    symbols: tuple[SymbolRecord, ...]


def _end_line(node: ast.AST) -> int:
    start = getattr(node, "lineno", 1)
    return int(getattr(node, "end_lineno", None) or start)


def parse_python_symbols(source: str, *, file_path: str) -> ParsedPython:
    """Parse Python source and extract top-level symbols and direct class methods."""

    tree = ast.parse(source, filename=file_path)
    symbols: list[SymbolRecord] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append(
                SymbolRecord(
                    file_path=file_path,
                    name=node.name,
                    kind="function",
                    line_start=node.lineno,
                    line_end=_end_line(node),
                )
            )
        elif isinstance(node, ast.ClassDef):
            symbols.append(
                SymbolRecord(
                    file_path=file_path,
                    name=node.name,
                    kind="class",
                    line_start=node.lineno,
                    line_end=_end_line(node),
                )
            )
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    symbols.append(
                        SymbolRecord(
                            file_path=file_path,
                            name=f"{node.name}.{child.name}",
                            kind="method",
                            line_start=child.lineno,
                            line_end=_end_line(child),
                        )
                    )
    symbols.sort(key=lambda item: (item.line_start, item.line_end, item.name))
    return ParsedPython(tree=tree, symbols=tuple(symbols))
