import ast
import posixpath
from pathlib import Path

SKIP = ["uv.lock"]


def root_of(package: str) -> str | None:
    for root in ("src", "."):
        if Path(root, package).exists() or Path(root, f"{package}.py").exists():
            return root
    return None


def python_imports(path: str, text: str):
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found = [(None, alias.name.split(".")) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            module = node.module.split(".") if node.module else []
            up = [".."] * (node.level - 1)
            base = posixpath.join(posixpath.dirname(path), *up) if node.level else None
            found = [(base, module + [alias.name]) for alias in node.names]
        else:
            continue
        for base, parts in found:
            base = base if base is not None else root_of(parts[0])
            if base is not None:
                yield node.lineno, posixpath.join(base, *parts)


IMPORTS = {"*.py": python_imports}
