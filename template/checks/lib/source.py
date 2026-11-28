import ast
import bisect
import fnmatch
import functools
import importlib.util
import io
import posixpath
import re
import subprocess
import sys
import tokenize
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

CONFIG_FILE = "checks.toml"
CHECKS_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    block: bool = False


@dataclass
class Spans:
    comments: list[Span] = field(default_factory=list)
    strings: list[Span] = field(default_factory=list)
    docstring_lines: list[tuple[int, int]] = field(default_factory=list)


@dataclass(frozen=True)
class Comment:
    first_line: int
    last_line: int
    block: bool
    text: str


@dataclass(frozen=True)
class Suppression:
    pattern: re.Pattern
    in_code: bool = False


@dataclass(frozen=True)
class Syntax:
    name: str
    scan: Callable[[str], Spans]
    suppressions: tuple[Suppression, ...] = ()


@dataclass
class Scanned:
    text: str
    comments: list[Comment]
    spans: Spans

    def code(self) -> str:
        return blank(self.text, self.spans.comments)

    def bare(self) -> str:
        return blank(self.text, self.spans.comments + self.spans.strings)


def blank(text: str, spans: list[Span]) -> str:
    chars = list(text)
    for span in spans:
        for i in range(span.start, span.end):
            if chars[i] != "\n":
                chars[i] = " "
    return "".join(chars)


@dataclass(frozen=True)
class Rules:
    line_markers: tuple[str, ...] = ()
    blocks: tuple[tuple[str, str], ...] = ()
    nested_blocks: bool = False
    strings: tuple[tuple[str, str, bool], ...] = ()
    marker_needs_word_start: bool = False
    marker_needs_line_start: bool = False
    backslash_escapes: bool = False
    heredocs: bool = False
    heredoc_end_may_be_indented: bool = False
    char_literals_and_raw_strings: bool = False


WORD_BREAKS = " \t\n;&|()"
HEREDOC = re.compile(r"<<(-?)[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")
RAW_STRING = re.compile(r'b?r(#*)"')


def lex(text: str, rules: Rules) -> Spans:
    spans = Spans()
    pending_heredocs: list[tuple[str, bool]] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "\n":
            i += 1
            for word, indented in pending_heredocs:
                i = skip_heredoc(text, i, word, indented, spans)
            pending_heredocs = []
            continue
        if rules.backslash_escapes and c == "\\":
            i += 2
            continue
        if rules.heredocs:
            end = arithmetic_end(text, i)
            if end is not None:
                i = end
                continue
        if (
            rules.heredocs
            and text.startswith("<<", i)
            and not text.startswith("<<<", i)
        ):
            match = HEREDOC.match(text, i)
            if match:
                indented = bool(match.group(1)) or rules.heredoc_end_may_be_indented
                pending_heredocs.append((match.group(3), indented))
                i = match.end()
                continue
        if rules.char_literals_and_raw_strings:
            end = char_or_raw_string_end(text, i)
            if end is not None:
                spans.strings.append(Span(i, end))
                i = end
                continue
        end = block_end(text, i, rules)
        if end is not None:
            spans.comments.append(Span(i, end, block=True))
            i = end
            continue
        if any(text.startswith(m, i) for m in rules.line_markers) and marker_counts(
            text, i, rules
        ):
            end = text.find("\n", i)
            end = n if end == -1 else end
            spans.comments.append(Span(i, end))
            i = end
            continue
        end = string_end(text, i, rules)
        if end is not None:
            spans.strings.append(Span(i, end))
            i = end
            continue
        i += 1
    return spans


def marker_counts(text: str, i: int, rules: Rules) -> bool:
    if rules.marker_needs_line_start:
        return text[text.rfind("\n", 0, i) + 1 : i].strip() == ""
    if rules.marker_needs_word_start:
        return i == 0 or text[i - 1] in WORD_BREAKS
    return True


def arithmetic_end(text: str, i: int) -> int | None:
    if text.startswith("$((", i):
        j = i + 3
    elif text.startswith("((", i) and (i == 0 or text[i - 1] in WORD_BREAKS):
        j = i + 2
    else:
        return None
    depth = 2
    while j < len(text) and depth:
        depth += {"(": 1, ")": -1}.get(text[j], 0)
        j += 1
    return j


def skip_heredoc(text: str, i: int, word: str, indented: bool, spans: Spans) -> int:
    start = i
    while i < len(text):
        end = text.find("\n", i)
        end = len(text) if end == -1 else end
        line = text[i:end]
        if (line.strip() if indented else line) == word:
            spans.strings.append(Span(start, i))
            return min(end + 1, len(text))
        i = end + 1
    spans.strings.append(Span(start, len(text)))
    return len(text)


def block_end(text: str, i: int, rules: Rules) -> int | None:
    for opener, closer in rules.blocks:
        if not text.startswith(opener, i):
            continue
        depth, j = 1, i + len(opener)
        while j < len(text) and depth:
            if rules.nested_blocks and text.startswith(opener, j):
                depth, j = depth + 1, j + len(opener)
            elif text.startswith(closer, j):
                depth, j = depth - 1, j + len(closer)
            else:
                j += 1
        return j
    return None


def string_end(text: str, i: int, rules: Rules) -> int | None:
    for opener, closer, escapes in rules.strings:
        if not text.startswith(opener, i):
            continue
        j = i + len(opener)
        while j < len(text):
            if escapes and text[j] == "\\":
                j += 2
            elif text.startswith(closer, j):
                return j + len(closer)
            else:
                j += 1
        return len(text)
    return None


def char_or_raw_string_end(text: str, i: int) -> int | None:
    after_identifier = i > 0 and (text[i - 1].isalnum() or text[i - 1] == "_")
    raw = None if after_identifier else RAW_STRING.match(text, i)
    if raw:
        closer = '"' + raw.group(1)
        end = text.find(closer, raw.end())
        return len(text) if end == -1 else end + len(closer)
    if text[i] != "'":
        return None
    if text.startswith("\\", i + 1):
        end = text.find("'", i + 3)
        return None if end == -1 else end + 1
    if i + 2 < len(text) and text[i + 2] == "'":
        return i + 3
    return None


def lexer(rules: Rules) -> Callable[[str], Spans]:
    return lambda text: lex(text, rules)


SHELL_RULES = Rules(
    line_markers=("#",),
    strings=(('"', '"', True), ("'", "'", False)),
    marker_needs_word_start=True,
    backslash_escapes=True,
    heredocs=True,
)
TOML_RULES = Rules(
    line_markers=("#",),
    strings=(
        ('"""', '"""', True),
        ("'''", "'''", False),
        ('"', '"', True),
        ("'", "'", False),
    ),
)


def scan_justfile(text: str) -> Spans:
    rules = replace(SHELL_RULES, heredoc_end_may_be_indented=True)
    spans = lex(text, rules)
    spans.comments = [c for c in spans.comments if not is_recipe_shebang(text, c)]
    return spans


def is_recipe_shebang(text: str, comment: Span) -> bool:
    if not text.startswith("#!", comment.start):
        return False
    line_start = text.rfind("\n", 0, comment.start) + 1
    if line_start == 0 or text[line_start : comment.start].strip():
        return False
    previous = text[text.rfind("\n", 0, line_start - 1) + 1 : line_start - 1]
    return bool(previous.strip()) and not previous[0].isspace()


YAML_BLOCK_SCALAR = re.compile(r"(?:^|[:\-][ \t])[ \t]*[|>][-+0-9]*[ \t]*$")


def scan_yaml(text: str) -> Spans:
    spans = Spans()
    block_indent = None
    offset = 0
    for line in text.splitlines(keepends=True):
        content = line.rstrip("\r\n")
        indent = len(content) - len(content.lstrip(" "))
        if block_indent is not None:
            if not content.strip() or indent > block_indent:
                spans.strings.append(Span(offset, offset + len(content)))
                offset += len(line)
                continue
            block_indent = None
        code_end = scan_yaml_line(content, offset, spans)
        if YAML_BLOCK_SCALAR.search(content[:code_end].rstrip()):
            key = content.lstrip(" ")
            while key.startswith("- "):
                key = key[2:].lstrip(" ")
            block_indent = len(content) - len(key)
        offset += len(line)
    return spans


def scan_yaml_line(content: str, offset: int, spans: Spans) -> int:
    j = 0
    while j < len(content):
        c = content[j]
        if c == "#" and (j == 0 or content[j - 1] in " \t"):
            spans.comments.append(Span(offset + j, offset + len(content)))
            return j
        if c in "'\"" and yaml_scalar_starts(content, j):
            end = content.find(c, j + 1)
            while c == '"' and end != -1 and content[end - 1] == "\\":
                end = content.find(c, end + 1)
            end = len(content) if end == -1 else end + 1
            spans.strings.append(Span(offset + j, offset + end))
            j = end
            continue
        j += 1
    return len(content)


def yaml_scalar_starts(content: str, j: int) -> bool:
    before = content[:j].rstrip(" \t")
    if not before:
        return True
    return before[-1] in "[{," or (before[-1] in ":-?" and len(before) < j)


def scan_py(text: str) -> Spans:
    try:
        spans = tokenized_spans(text)
    except (tokenize.TokenError, SyntaxError):
        return lex(text, TOML_RULES)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return spans
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            spans.docstring_lines.append((node.lineno, node.end_lineno))
    return spans


def tokenized_spans(text: str) -> Spans:
    line_starts = [0] + [m.end() for m in re.finditer("\n", text)]

    def offset(position: tuple[int, int]) -> int:
        return line_starts[position[0] - 1] + position[1]

    spans = Spans()
    nested_string_start = None
    depth = 0
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        kind = tokenize.tok_name[token.type]
        if kind.endswith("STRING_START"):
            if depth == 0:
                nested_string_start = token.start
            depth += 1
        elif kind.endswith("STRING_END"):
            depth -= 1
            if depth == 0:
                spans.strings.append(
                    Span(offset(nested_string_start), offset(token.end))
                )
        elif depth == 0 and token.type == tokenize.STRING:
            spans.strings.append(Span(offset(token.start), offset(token.end)))
        elif depth == 0 and token.type == tokenize.COMMENT:
            spans.comments.append(Span(offset(token.start), offset(token.end)))
    return spans


JINJA = re.compile(
    r"\{%-?\s*raw\s*-?%\}|\{%-?\s*endraw\s*-?%\}|\{#.*?#\}|\{\{.*?\}\}|\{%.*?%\}",
    re.DOTALL,
)


def without_jinja(text: str) -> tuple[str, list[Span]]:
    chars = list(text)
    comments = []
    in_raw = False
    for match in JINJA.finditer(text):
        tag = match.group()
        is_raw_tag = re.fullmatch(r"\{%-?\s*(end)?raw\s*-?%\}", tag)
        if in_raw and not (is_raw_tag and "endraw" in tag):
            continue
        if is_raw_tag:
            in_raw = "endraw" not in tag
        elif tag.startswith("{#"):
            comments.append(Span(match.start(), match.end(), block=True))
        filler = "_" if tag.startswith("{{") else " "
        for i in range(match.start(), match.end()):
            if chars[i] != "\n":
                chars[i] = filler
    return "".join(chars), comments


def with_jinja(syntax: "Syntax | None") -> Syntax:
    def scan(text: str) -> Spans:
        rendered, jinja_comments = without_jinja(text)
        spans = syntax.scan(rendered) if syntax else Spans()
        spans.comments.extend(jinja_comments)
        return spans

    name = f"{syntax.name}+jinja" if syntax else "jinja"
    return Syntax(name, scan, syntax.suppressions if syntax else ())


def suppressions(*comment_patterns: str, code: tuple[str, ...] = ()):
    found = [Suppression(re.compile(p, re.IGNORECASE)) for p in comment_patterns]
    return tuple(found + [Suppression(re.compile(p), in_code=True) for p in code])


SHELL = Syntax("shell", lexer(SHELL_RULES), suppressions(r"shellcheck\s+disable"))
JUSTFILE = Syntax("justfile", scan_justfile, SHELL.suppressions)
YAML = Syntax("yaml", scan_yaml, suppressions(r"yamllint\s+disable"))
TOML = Syntax("toml", lexer(TOML_RULES))
IGNORE = Syntax(
    "ignore", lexer(Rules(line_markers=("#",), marker_needs_line_start=True))
)
EDITORCONFIG = Syntax(
    "editorconfig",
    lexer(Rules(line_markers=("#", ";"), marker_needs_line_start=True)),
)
PY = Syntax(
    "py",
    scan_py,
    suppressions(
        r"\bnoqa\b",
        r"\btype:\s*ignore\b",
        r"\bpyright:\s*(ignore|basic)\b",
        r"\bpyright:.*\breport\w+\s*=\s*(false|none)\b",
        r"\bpylint:\s*disable\b",
        r"\bmypy:\s*ignore",
        r"\bnosec\b",
    ),
)

CORE_SYNTAXES = {
    "*.sh": SHELL,
    "*.bash": SHELL,
    "justfile": JUSTFILE,
    "Justfile": JUSTFILE,
    ".justfile": JUSTFILE,
    "*.just": JUSTFILE,
    "*.yml": YAML,
    "*.yaml": YAML,
    "*.toml": TOML,
    ".*ignore": IGNORE,
    ".gitattributes": IGNORE,
    ".editorconfig": EDITORCONFIG,
    "*.py": PY,
    "*.pyi": PY,
}
SHEBANGS = {
    re.compile(r"^#!\S*\b(env\s+(-\S+\s+)*)?(ba|da|z)?sh\b"): SHELL,
    re.compile(r"^#!.*\b(uv run|py\w*)\b"): PY,
}


def matches(path: str, pattern: str) -> bool:
    if pattern.endswith("/"):
        return path.startswith(pattern)
    if "/" in pattern:
        return fnmatch.fnmatchcase(path, pattern)
    return fnmatch.fnmatchcase(path.rsplit("/", 1)[-1], pattern)


def without_jinja_suffix(path: str) -> str:
    return path.removesuffix(".jinja")


_config = None


def config() -> dict:
    global _config
    if _config is None:
        try:
            with open(CONFIG_FILE, "rb") as file:
                _config = tomllib.load(file)
        except FileNotFoundError:
            _config = {}
        except tomllib.TOMLDecodeError as error:
            sys.exit(f"{CONFIG_FILE}: not valid TOML ({error}). Fix it, then rerun.")
    return _config


_languages = None


def languages() -> list:
    global _languages
    if _languages is None:
        folders = [CHECKS_DIR / "languages"]
        for pattern in config().get("languages", {}).get("folders", []):
            folders.extend(sorted(Path().glob(pattern)))
        _languages = []
        for folder in folders:
            for module_path in sorted(Path(folder).glob("*.py")):
                name = f"checks_language_{len(_languages)}_{module_path.stem}"
                spec = importlib.util.spec_from_file_location(name, module_path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                _languages.append(module)
    return _languages


def checked_folders() -> list[str]:
    folders = config().get("skip", {}).get("except", [])
    if not isinstance(folders, list) or not all(isinstance(f, str) for f in folders):
        sys.exit(
            f'{CONFIG_FILE}: [skip] except is a list of folders, like ["addons/mine/"].'
        )
    return [posixpath.normpath(f.strip()) for f in folders]


def in_checked_folder(path: str, folder: str) -> bool:
    return any(
        p == folder or p.startswith(folder + "/")
        for p in (path, without_jinja_suffix(path))
    )


def skipped(path: str) -> bool:
    patterns = list(config().get("skip", {}).get("paths", []))
    for language in languages():
        patterns.extend(getattr(language, "SKIP", []))
    stripped = without_jinja_suffix(path)
    checked = [f for f in checked_folders() if in_checked_folder(path, f)]

    def lifted(pattern: str) -> bool:
        return "/" in pattern and any(matches(f + "/", pattern) for f in checked)

    return any(
        (matches(path, p) or matches(stripped, p)) and not lifted(p) for p in patterns
    )


@functools.cache
def listed_files() -> tuple[str, ...]:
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


def project_files() -> list[str]:
    files = listed_files()
    for folder in checked_folders():
        if not any(in_checked_folder(file, folder) for file in files):
            sys.exit(
                f"{CONFIG_FILE}: [skip] except names {folder}, which holds no files. "
                "Fix the path (it's case-sensitive) or remove it."
            )
    return [p for p in files if not skipped(p)]


def syntaxes_by_name() -> dict[str, Syntax]:
    named = {s.name: s for s in CORE_SYNTAXES.values()}
    for language in languages():
        named.update({s.name: s for s in getattr(language, "SYNTAXES", {}).values()})
    return named


def syntax_for(path: str, text: str) -> Syntax | None:
    named = syntaxes_by_name()
    stripped = without_jinja_suffix(path)
    found = None
    for name, patterns in config().get("types", {}).items():
        if name not in named:
            sys.exit(
                f"{CONFIG_FILE}: [types] names '{name}', which isn't a known type. "
                f"Use one of: {', '.join(sorted(named))}."
            )
        if found is None and any(matches(path, p) for p in patterns):
            found = named[name]
    patterns = [getattr(language, "SYNTAXES", {}) for language in languages()]
    for pattern, syntax in [i for p in patterns + [CORE_SYNTAXES] for i in p.items()]:
        if found is None and matches(stripped, pattern):
            found = syntax
    if found is None:
        first_line = text.split("\n", 1)[0]
        found = next((s for p, s in SHEBANGS.items() if p.search(first_line)), None)
    return with_jinja(found) if stripped != path else found


def scan(text: str, syntax: Syntax) -> Scanned:
    spans = syntax.scan(text)
    line_starts = [0] + [m.end() for m in re.finditer("\n", text)]

    def line_at(offset: int) -> int:
        return bisect.bisect_right(line_starts, offset)

    comments = []
    for span in spans.comments:
        if span.start == 0 and text.startswith("#!"):
            continue
        end = max(span.start, span.end - 1)
        comments.append(
            Comment(
                line_at(span.start),
                line_at(end),
                span.block,
                text[span.start : span.end],
            )
        )
    for first, last in spans.docstring_lines:
        text_lines = text.split("\n")[first - 1 : last]
        comments.append(Comment(first, last, False, "\n".join(text_lines)))
    comments.sort(key=lambda c: (c.first_line, c.last_line))
    return Scanned(text, comments, spans)


def read(path: str) -> str | None:
    data = Path(path).read_bytes()
    if b"\0" in data:
        return None
    return data.decode("utf-8", errors="replace")


def scan_file(path: str) -> tuple[Scanned, Syntax] | None:
    text = read(path)
    if text is None:
        return None
    syntax = syntax_for(path, text)
    if syntax is None:
        return None
    return scan(text, syntax), syntax


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


@functools.cache
def module_root_suffixes() -> tuple[str, ...]:
    return tuple(
        suffix
        for language in languages()
        for suffix in getattr(language, "MODULE_ROOT_SUFFIXES", ())
    )


def in_folder(path: str, folder: str) -> bool:
    path, folder = posixpath.normpath(path), posixpath.normpath(folder)
    stem, suffix = posixpath.splitext(path)
    return (
        path == folder
        or path.startswith(folder + "/")
        or (stem == folder and suffix in module_root_suffixes())
    )
