import re
import tomllib
from pathlib import Path

import source

RUST = source.Syntax(
    "rust",
    source.lexer(
        source.Rules(
            line_markers=("//",),
            blocks=(("/*", "*/"),),
            nested_blocks=True,
            strings=(('"', '"', True),),
            char_literals_and_raw_strings=True,
        )
    ),
    source.suppressions(
        code=(
            r"#!?\[\s*(allow|expect)\s*\(",
            r"#!?\[\s*cfg_attr\s*\([^\]]*\b(allow|expect)\s*\(",
        )
    ),
)
SYNTAXES = {"*.rs": RUST}
SKIP = ["Cargo.lock"]

USE = re.compile(r"\buse\s+([^;]+);")
PATH = re.compile(r"(?<![\w:])(\w+)((?:\s*::\s*\w+)+)")


def crate_name() -> str:
    try:
        with open("Cargo.toml", "rb") as file:
            return tomllib.load(file)["package"]["name"].replace("-", "_")
    except (FileNotFoundError, KeyError, tomllib.TOMLDecodeError):
        return "crate"


def module_of(path: str) -> list[str] | None:
    parts = Path(path).with_suffix("").parts
    if parts[:1] != ("src",):
        return None
    parts = list(parts[1:])
    if parts in (["lib"], ["main"]):
        return []
    if parts and parts[-1] == "mod":
        parts.pop()
    return parts


def module_folder(parts: list[str]) -> str | None:
    for count in range(len(parts), 0, -1):
        candidate = Path("src", *parts[:count])
        if candidate.is_dir() or candidate.with_suffix(".rs").is_file():
            return candidate.as_posix()
    return None


def expand_use(tree: str) -> list[str]:
    tree = re.sub(r"\s+as\s+\w+", "", tree)
    tree = re.sub(r"\s+", "", tree)
    brace = tree.find("{")
    if brace == -1:
        return [tree]
    prefix = tree[:brace].removesuffix("::")
    inner = tree[brace + 1 : tree.rfind("}")]
    items, depth, start = [], 0, 0
    for i, c in enumerate(inner):
        depth += {"{": 1, "}": -1}.get(c, 0)
        if c == "," and depth == 0:
            items.append(inner[start:i])
            start = i + 1
    items.append(inner[start:])
    paths = []
    for item in filter(None, items):
        if item == "self":
            paths.append(prefix)
        else:
            paths.extend(expand_use(f"{prefix}::{item}" if prefix else item))
    return paths


def resolve(segments: list[str], current: list[str], crate: str) -> str | None:
    head, rest = segments[0], segments[1:]
    if head in ("crate", crate):
        return module_folder(rest)
    if head in ("self", "super"):
        base = list(current)
        while segments and segments[0] == "super":
            base = base[:-1]
            segments = segments[1:]
        if segments and segments[0] == "self":
            segments = segments[1:]
        return module_folder(base + segments) if base + segments else None
    if module_folder(current + [head]) == Path("src", *current, head).as_posix():
        return module_folder(current + segments)
    return None


# shortcut: paths are found by regex, so macros and #[path] modules are missed. Use a Rust parser if bans need them.
def rust_imports(path: str, text: str, files: list[str]):
    current = module_of(path)
    crate = crate_name()
    bare = source.scan(text, RUST).bare()
    found = []
    for match in USE.finditer(bare):
        for use_path in expand_use(match.group(1)):
            segments = [s for s in use_path.split("::") if s]
            target = resolve(segments, current or [], crate) if segments else None
            if target:
                found.append((source.line_of(text, match.start()), target))
    for match in PATH.finditer(bare):
        segments = [match.group(1)] + re.findall(r"\w+", match.group(2))
        target = resolve(segments, current or [], crate)
        if target:
            found.append((source.line_of(text, match.start()), target))
    return found


IMPORTS = {"*.rs": rust_imports}
