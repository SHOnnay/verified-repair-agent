"""Static parsing for supported Python package manifests."""

from __future__ import annotations

import ast
import re
import tokenize
import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from verirepo.models import ManifestInfo

if TYPE_CHECKING:
    from pathlib import Path

_INLINE_COMMENT_RE = re.compile(r"\s+#.*$")
_DEPENDENCY_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")

_UNSUPPORTED_PREVIEW_LIMIT = 3


def _sanitized_error(exc: BaseException, path: Path) -> str:
    message = str(exc)
    for raw_path in {str(path), path.as_posix(), repr(str(path))}:
        message = message.replace(raw_path, "<repository-file>")
    return f"{type(exc).__name__}: {message}"


@dataclass(frozen=True, slots=True)
class ManifestParseResult:
    """Public manifest record plus entry-point metadata used internally."""

    info: ManifestInfo
    console_scripts: tuple[str, ...] = ()


def dependency_key(requirement: str) -> str | None:
    """Derive a normalized distribution key without claiming full PEP 508 parsing."""

    match = _DEPENDENCY_NAME_RE.match(requirement)
    if match is None:
        return None
    return re.sub(r"[-_.]+", "-", match.group(1).lower())


def _deduplicate(values: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value.strip() for value in values if value.strip()))


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _poetry_dependencies(data: dict[str, Any]) -> list[str]:
    tool = data.get("tool")
    if not isinstance(tool, dict):
        return []
    poetry = tool.get("poetry")
    if not isinstance(poetry, dict):
        return []
    dependencies = poetry.get("dependencies")
    if not isinstance(dependencies, dict):
        return []

    result: list[str] = []
    for name, specification in dependencies.items():
        if not isinstance(name, str) or name.lower() == "python":
            continue
        if isinstance(specification, str):
            result.append(f"{name}{specification}" if specification != "*" else name)
        elif isinstance(specification, dict):
            version = specification.get("version")
            if isinstance(version, str) and version != "*":
                result.append(f"{name}{version}")
            else:
                result.append(name)
    return result


def _pyproject_console_scripts(data: dict[str, Any]) -> list[str]:
    project = data.get("project")
    if not isinstance(project, dict):
        return []
    scripts: list[str] = []
    for table_name in ("scripts", "gui-scripts"):
        table = project.get(table_name)
        if isinstance(table, dict):
            scripts.extend(value for value in table.values() if isinstance(value, str))
    entry_points = project.get("entry-points")
    if isinstance(entry_points, dict):
        console = entry_points.get("console_scripts")
        if isinstance(console, dict):
            scripts.extend(value for value in console.values() if isinstance(value, str))
    return scripts


def parse_pyproject(path: Path) -> ManifestParseResult:
    """Parse PEP 621 dependencies and common Poetry dependency declarations."""

    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError, MemoryError) as exc:
        return ManifestParseResult(
            info=ManifestInfo(
                manifest_type="pyproject.toml",
                dependencies=(),
                warning=f"Could not parse pyproject.toml: {_sanitized_error(exc, path)}",
            )
        )

    dependencies: list[str] = []
    project = data.get("project")
    if isinstance(project, dict):
        dependencies.extend(_string_list(project.get("dependencies")))
        optional = project.get("optional-dependencies")
        if isinstance(optional, dict):
            for group in sorted(optional):
                dependencies.extend(_string_list(optional[group]))
    dependencies.extend(_poetry_dependencies(data))

    return ManifestParseResult(
        info=ManifestInfo(
            manifest_type="pyproject.toml",
            dependencies=_deduplicate(dependencies),
        ),
        console_scripts=_deduplicate(_pyproject_console_scripts(data)),
    )


def _logical_requirement_lines(text: str) -> list[str]:
    logical: list[str] = []
    current = ""
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if current:
            current += stripped
        else:
            current = stripped
        if current.endswith("\\"):
            current = current[:-1].rstrip() + " "
            continue
        logical.append(current)
        current = ""
    if current:
        logical.append(current)
    return logical


def parse_requirements(path: Path) -> ManifestParseResult:
    """Parse direct requirement lines without resolving includes or indexes."""

    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return ManifestParseResult(
            info=ManifestInfo(
                manifest_type="requirements.txt",
                dependencies=(),
                warning=f"Could not parse requirements.txt: {_sanitized_error(exc, path)}",
            )
        )

    dependencies: list[str] = []
    unsupported: list[str] = []
    for raw_requirement in _logical_requirement_lines(text):
        if not raw_requirement or raw_requirement.startswith("#"):
            continue
        normalized_requirement = _INLINE_COMMENT_RE.sub("", raw_requirement).strip()
        if not normalized_requirement:
            continue
        if normalized_requirement.startswith(("-", "--")):
            unsupported.append(normalized_requirement)
            continue
        dependencies.append(normalized_requirement)

    warning = None
    if unsupported:
        preview = ", ".join(unsupported[:_UNSUPPORTED_PREVIEW_LIMIT])
        suffix = " ..." if len(unsupported) > _UNSUPPORTED_PREVIEW_LIMIT else ""
        warning = f"Ignored unsupported requirements directives: {preview}{suffix}"
    return ManifestParseResult(
        info=ManifestInfo(
            manifest_type="requirements.txt",
            dependencies=_deduplicate(dependencies),
            warning=warning,
        )
    )


def _call_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _literal_string_sequence(node: ast.AST) -> list[str] | None:
    try:
        value = ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, RecursionError, MemoryError):
        return None
    if isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value):
        return list(value)
    return None


def _literal_extras(node: ast.AST) -> list[str] | None:
    try:
        value = ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, RecursionError, MemoryError):
        return None
    if not isinstance(value, dict):
        return None
    result: list[str] = []
    for items in value.values():
        if isinstance(items, (list, tuple)) and all(isinstance(item, str) for item in items):
            result.extend(items)
        else:
            return None
    return result


def _literal_console_scripts(node: ast.AST) -> list[str] | None:
    try:
        value = ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, RecursionError, MemoryError):
        return None
    if not isinstance(value, dict):
        return None
    console = value.get("console_scripts")
    if not isinstance(console, (list, tuple)):
        return []
    scripts: list[str] = []
    for item in console:
        if not isinstance(item, str) or "=" not in item:
            return None
        scripts.append(item.split("=", maxsplit=1)[1].strip())
    return scripts


def parse_setup_py(path: Path) -> ManifestParseResult:  # noqa: PLR0912
    """Extract literal setup() metadata through AST inspection only."""

    try:
        with tokenize.open(path) as handle:
            source = handle.read()
        tree = ast.parse(source, filename=str(path))
    except (
        OSError,
        UnicodeDecodeError,
        SyntaxError,
        ValueError,
        RecursionError,
        MemoryError,
    ) as exc:
        return ManifestParseResult(
            info=ManifestInfo(
                manifest_type="setup.py",
                dependencies=(),
                warning=f"Could not statically parse setup.py: {_sanitized_error(exc, path)}",
            )
        )

    dependencies: list[str] = []
    console_scripts: list[str] = []
    dynamic_fields: list[str] = []
    found_setup = False
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or _call_name(node.func) != "setup":
            continue
        found_setup = True
        for keyword in node.keywords:
            if keyword.arg == "install_requires":
                values = _literal_string_sequence(keyword.value)
                if values is None:
                    dynamic_fields.append("install_requires")
                else:
                    dependencies.extend(values)
            elif keyword.arg == "extras_require":
                values = _literal_extras(keyword.value)
                if values is None:
                    dynamic_fields.append("extras_require")
                else:
                    dependencies.extend(values)
            elif keyword.arg == "entry_points":
                values = _literal_console_scripts(keyword.value)
                if values is None:
                    dynamic_fields.append("entry_points")
                else:
                    console_scripts.extend(values)
        break

    warning_parts: list[str] = []
    if not found_setup:
        warning_parts.append("No static setup() call was found")
    if dynamic_fields:
        warning_parts.append(
            "Could not evaluate dynamic fields: " + ", ".join(sorted(set(dynamic_fields)))
        )
    warning = "; ".join(warning_parts) or None
    return ManifestParseResult(
        info=ManifestInfo(
            manifest_type="setup.py",
            dependencies=_deduplicate(dependencies),
            warning=warning,
        ),
        console_scripts=_deduplicate(console_scripts),
    )


def parse_manifest(path: Path) -> ManifestParseResult | None:
    """Dispatch a supported manifest file to its static parser."""

    if path.name == "pyproject.toml":
        return parse_pyproject(path)
    if path.name == "requirements.txt":
        return parse_requirements(path)
    if path.name == "setup.py":
        return parse_setup_py(path)
    return None
