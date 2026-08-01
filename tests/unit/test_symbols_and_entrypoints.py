from __future__ import annotations

from verirepo.repository.entrypoints import detect_entry_point
from verirepo.repository.symbols import parse_python_symbols


def test_extracts_top_level_symbols_and_methods() -> None:
    source = """
async def fetch():
    return None

class Service:
    def run(self):
        return True

    async def stop(self):
        return None
""".strip()
    parsed = parse_python_symbols(source, file_path="service.py")
    assert [(item.name, item.kind) for item in parsed.symbols] == [
        ("fetch", "function"),
        ("Service", "class"),
        ("Service.run", "method"),
        ("Service.stop", "method"),
    ]


def test_detects_main_guard_and_console_script() -> None:
    parsed = parse_python_symbols(
        "if __name__ == '__main__':\n    print('run')\n",
        file_path="pkg/cli.py",
    )
    is_entry, reason = detect_entry_point(
        file_path="pkg/cli.py",
        tree=parsed.tree,
        console_scripts=("pkg.cli:main",),
    )
    assert is_entry is True
    assert reason is not None
    assert "conventional" in reason
    assert "console script" in reason
    assert "__main__" in reason


def test_detects_fastapi_constructor() -> None:
    parsed = parse_python_symbols(
        "from fastapi import FastAPI\napp = FastAPI()\n",
        file_path="api/server.py",
    )
    is_entry, reason = detect_entry_point(
        file_path="api/server.py",
        tree=parsed.tree,
        console_scripts=(),
    )
    assert is_entry is True
    assert reason == "constructs FastAPI"
