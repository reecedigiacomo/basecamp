import functools
import re
from pathlib import PurePosixPath

import source

GDSCRIPT = source.Syntax(
    "gdscript",
    source.lexer(
        source.Rules(
            line_markers=("#",),
            strings=(
                ('"""', '"""', True),
                ("'''", "'''", True),
                ('"', '"', True),
                ("'", "'", True),
            ),
        )
    ),
    source.suppressions(
        r"\bgdlint\s*:\s*(ignore|disable)",
        code=(r"@warning_ignore\w*\s*\(",),
    ),
)
GDSHADER = source.Syntax(
    "gdshader",
    source.lexer(
        source.Rules(
            line_markers=("//",),
            blocks=(("/*", "*/"),),
            strings=(('"', '"', True),),
        )
    ),
)
SYNTAXES = {
    "*.gd": GDSCRIPT,
    "*.gdshader": GDSHADER,
    "*.gdshaderinc": GDSHADER,
    ".gdformatrc": source.YAML,
    ".gdlintrc": source.YAML,
}
SKIP = [
    "addons/",
    "project.godot",
    "*.tscn",
    "*.tres",
    "*.import",
    "*.uid",
    ".gdtoolkit-constraints.txt",
]

RESOURCE = re.compile(
    r"""\b(?:preload|load)\s*\(\s*["']([^"']+)["']|\bextends\s+["']([^"']+)["']"""
)
CLASS_NAME = re.compile(r"^class_name\s+(\w+)", re.MULTILINE)


def resource_path(path: str, reference: str) -> str:
    if reference.startswith("res://"):
        return reference.removeprefix("res://")
    return (PurePosixPath(path).parent / reference).as_posix()


@functools.cache
def class_names(files: tuple[str, ...]) -> dict[str, str]:
    names = {}
    for file in files:
        if file.endswith(".gd"):
            for match in CLASS_NAME.finditer(source.read(file) or ""):
                names[match.group(1)] = file
    return names


def gdscript_imports(path: str, text: str, files: list[str]):
    scanned = source.scan(text, GDSCRIPT)
    found = []
    for match in RESOURCE.finditer(scanned.code()):
        reference = match.group(1) or match.group(2)
        found.append(
            (source.line_of(text, match.start()), resource_path(path, reference))
        )
    bare = scanned.bare()
    for name, file in class_names(tuple(files)).items():
        if file != path:
            for match in re.finditer(rf"\b{name}\b", bare):
                found.append((source.line_of(text, match.start()), file))
    return found


IMPORTS = {"*.gd": gdscript_imports}
