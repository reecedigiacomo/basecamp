import ast
from pathlib import Path, PurePosixPath

IMPORT_ROOTS = ("src", ".")
SKIP = ["uv.lock"]
MODULE_ROOT_SUFFIXES = (".py",)


def module_path(base: PurePosixPath, parts: list[str]) -> str | None:
    for count in range(len(parts), 0, -1):
        candidate = base.joinpath(*parts[:count])
        if Path(candidate).is_dir():
            init = candidate / "__init__.py"
            return (init if Path(init).is_file() else candidate).as_posix()
        if Path(f"{candidate}.py").is_file():
            return f"{candidate.as_posix()}.py"
    return None


def resolve(module: str) -> str | None:
    for root in IMPORT_ROOTS:
        found = module_path(PurePosixPath(root), module.split("."))
        if found:
            return found
    return None


def python_imports(path: str, text: str, files: tuple[str, ...]):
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
                module_path(base, parts + [alias.name]) or base.as_posix()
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
