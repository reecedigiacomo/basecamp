import ast
from pathlib import Path, PurePosixPath

IMPORT_ROOTS = ("src", ".")
SKIP = ["uv.lock"]


def module_folder(base: PurePosixPath, parts: list[str]) -> str | None:
    for count in range(len(parts), 0, -1):
        candidate = base.joinpath(*parts[:count])
        if Path(candidate).is_dir() or Path(f"{candidate}.py").is_file():
            return candidate.as_posix()
    return None


def resolve(module: str) -> str | None:
    for root in IMPORT_ROOTS:
        found = module_folder(PurePosixPath(root), module.split("."))
        if found:
            return found
    return None


def python_imports(path: str, text: str, files: list[str]):
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets = [resolve(alias.name) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level:
            base = PurePosixPath(path).parent
            for _ in range(node.level - 1):
                base = base.parent
            parts = node.module.split(".") if node.module else []
            targets = [
                module_folder(base, parts + [alias.name]) or base.as_posix()
                for alias in node.names
            ]
        elif isinstance(node, ast.ImportFrom):
            targets = [
                resolve(f"{node.module}.{alias.name}") or resolve(node.module)
                for alias in node.names
            ]
        else:
            continue
        found.extend((node.lineno, t) for t in targets if t)
    return found


IMPORTS = {"*.py": python_imports}
