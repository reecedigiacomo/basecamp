import fnmatch
import importlib.util
import posixpath
import re
import subprocess
import sys
import tomllib
from functools import cache
from pathlib import Path
from typing import ClassVar

from pygments.lexer import DelegatingLexer, inherit
from pygments.lexers import get_lexer_by_name, get_lexer_for_filename
from pygments.lexers.shell import BashLexer
from pygments.lexers.templates import DjangoLexer
from pygments.token import Comment, Punctuation, String
from pygments.util import ClassNotFound

CONFIG_FILE = "checks.toml"
LEXERS = {
    "justfile": "just",
    "*.just": "just",
    ".*ignore": "bash",
    ".gitattributes": "bash",
    "*.md": "text",
    "*.markdown": "text",
}
SHEBANGS = {r"#!.*\b(py\w*|uv run)\b": "py", r"#!.*\b(ba|da|z)?sh\b": "bash"}
SUPPRESSIONS = {
    "bash": [r"shellcheck\s+disable"],
    "yaml": [r"yamllint\s+disable"],
    "py": [
        r"\bnoqa\b",
        r"\btype:\s*ignore\b",
        r"\bpyright:\s*(ignore|basic)\b",
        r"\bpyright:.*\breport\w+\s*=\s*(false|none)\b",
        r"\bpylint:\s*disable\b",
        r"\bmypy:\s*ignore",
        r"\bnosec\b",
    ],
}

DOCSTRING_OWNERS = {"def", "class"}
HEREDOC = r"""<<(-)?[ \t]*(["']?)\\?(\w+)\2[^\n]*\n(?:[^\n]*\n)*?{}\3(?=\n|\Z)"""
SHELL_HEREDOC = (HEREDOC.format(r"(?(1)\t*)"), String.Heredoc)
RECIPE_HEREDOC = (HEREDOC.format(r"[ \t]*"), String.Heredoc)


class HeredocBashLexer(BashLexer):
    tokens: ClassVar[dict] = {"basic": [SHELL_HEREDOC, inherit]}


class JustLexer(BashLexer):
    tokens: ClassVar[dict] = {"basic": [RECIPE_HEREDOC, inherit]}


@cache
def config() -> dict:
    try:
        return tomllib.loads(Path(CONFIG_FILE).read_text())
    except FileNotFoundError:
        return {}
    except tomllib.TOMLDecodeError as error:
        sys.exit(f"{CONFIG_FILE}: not valid TOML ({error}). Fix it, then rerun.")


@cache
def languages() -> list:
    folders = [Path(__file__).resolve().parent.parent / "languages"]
    for pattern in config().get("languages", {}).get("folders", []):
        folders += sorted(Path().glob(pattern))
    modules = []
    for path in [p for folder in folders for p in sorted(folder.glob("*.py"))]:
        spec = importlib.util.spec_from_file_location(f"lang{len(modules)}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    return modules


def gathered(name: str, core):
    for language in languages():
        extra = getattr(language, name, type(core)())
        core = core + extra if isinstance(core, list) else core | extra
    return core


def matches(path: str, pattern: str) -> bool:
    if pattern.endswith("/"):
        return path.startswith(pattern)
    return fnmatch.fnmatchcase(path if "/" in pattern else Path(path).name, pattern)


def in_folder(path: str, folder: str) -> bool:
    path, folder = posixpath.normpath(path), posixpath.normpath(folder)
    return path == folder or path.startswith(folder + "/")


@cache
def all_files() -> tuple[str, ...]:
    try:
        listed = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        sys.exit("checks: this isn't a git repository. Run `git init`, then rerun.")
    paths = sorted({p for p in listed.split("\0") if p})
    return tuple(p for p in paths if Path(p).is_file() and not Path(p).is_symlink())


def files() -> list[str]:
    skips = config().get("skip", {}).get("paths", []) + gathered("SKIP", [])
    return [
        path
        for path in all_files()
        if not any(matches(n, s) for s in skips for n in (path, unjinja(path)))
    ]


def unjinja(path: str) -> str:
    return path.removesuffix(".jinja")


def read(path: str) -> str | None:
    data = Path(path).read_bytes()
    return None if b"\0" in data else data.decode("utf-8", errors="replace")


def lexer_alias(path: str, text: str) -> str | None:
    for alias, patterns in config().get("types", {}).items():
        if any(matches(path, p) for p in patterns):
            return alias
    for pattern, alias in gathered("LEXERS", LEXERS).items():
        if matches(unjinja(path), pattern):
            return alias
    try:
        return get_lexer_for_filename(unjinja(path)).aliases[0]
    except ClassNotFound:
        return next((a for s, a in SHEBANGS.items() if re.match(s, text)), None)


def lexer_for(path: str, text: str):
    alias = lexer_alias(path, text)
    try:
        root = (
            JustLexer if alias == "just" else alias and type(get_lexer_by_name(alias))
        )
    except ClassNotFound:
        sys.exit(
            f"{CONFIG_FILE}: [types] names '{alias}', which isn't a Pygments lexer name, like bash or yaml."
        )
    root = HeredocBashLexer if root is BashLexer else root
    aliases = root.aliases if root else []
    if path != unjinja(path):
        return aliases, DelegatingLexer(root, DjangoLexer) if root else DjangoLexer()
    return aliases, root() if root else None


def lex(text: str, lexer) -> list[tuple[int, int, object, str]]:
    found, line, offset = [], 1, 0
    for start, kind, value in lexer.get_tokens_unprocessed(text + "\n"):
        line += text.count("\n", offset, start)
        offset = start
        found.append((line, start, kind, value))
    return found


def tokens(path: str):
    text = read(path)
    aliases, lexer = lexer_for(path, text) if text is not None else ([], None)
    return aliases, text, lex(text, lexer) if lexer else []


def is_comment(kind) -> bool:
    return (kind in Comment or kind in String.Doc) and not (
        kind in Comment.Preproc or kind in Comment.Hashbang
    )


def is_shebang(lines: list[str], line: int, value: str) -> bool:
    if not value.startswith("#!"):
        return False
    if line == 1:
        return True
    recipe_header, current = lines[line - 2], lines[line - 1]
    return recipe_header[:1] not in ("", " ", "\t") and current[:1] in (" ", "\t")


def misread_docstrings(found: list) -> set[int]:
    misread, header, statement, depth = set(), [], [], 0
    owners = gathered("DOCSTRING_OWNERS", DOCSTRING_OWNERS)
    for _, start, kind, value in found:
        if kind in String.Doc and value.startswith(('"""', "'''")):
            opens_body = header[-1:] == [":"] and owners & set(header[:2])
            if statement or (header and not opens_body):
                misread.add(start)
        if kind in Comment or kind in String.Affix or not value.strip():
            if "\n" in value and not depth and statement:
                header, statement = statement, []
            continue
        if kind in Punctuation:
            depth += (value in ("(", "[", "{")) - (value in (")", "]", "}"))
        statement.append(value)
    return misread


def comments(path: str) -> list[tuple[int, int, bool]]:
    _, text, found = tokens(path)
    lines, merged, end = (text or "").split("\n"), [], -1
    misread = misread_docstrings(found)
    for line, start, kind, value in found:
        if start in misread or not is_comment(kind) or is_shebang(lines, line, value):
            continue
        last = line + value.rstrip("\n").count("\n")
        if merged and start == end:
            merged[-1][1] = last
        else:
            block = kind in Comment.Multiline or value.startswith(("/*", "{#"))
            merged.append([line, last, block])
        end = start + len(value)
    return [tuple(c) for c in merged]


def blank(found: list, *kinds) -> str:
    return "".join(
        re.sub(r"[^\n]", " ", value)
        if any(kind in k for k in kinds) and kind not in Comment.Preproc
        else value
        for _, _, kind, value in found
    )


def code(text: str, alias: str, keep_strings: bool = False) -> str:
    found = lex(text, get_lexer_by_name(alias))
    return blank(found, Comment) if keep_strings else blank(found, Comment, String)


def suppressions(path: str) -> list[tuple[int, str]]:
    aliases, _, found = tokens(path)
    known = gathered("SUPPRESSIONS", SUPPRESSIONS)
    patterns = [p for alias in aliases for p in known.get(alias, [])]
    shown = blank(found, String)
    return [
        (line_of(shown, match.start()), match.group())
        for pattern in patterns
        for match in re.finditer(pattern, shown, re.IGNORECASE)
    ]


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def imports(path: str) -> list[tuple[int, str]]:
    resolvers = gathered("IMPORTS", {})
    resolver = next((r for p, r in resolvers.items() if matches(path, p)), None)
    text = read(path) if resolver else None
    found = resolver(path, text) if text is not None else []
    return sorted({(line, posixpath.normpath(target)) for line, target in found})
