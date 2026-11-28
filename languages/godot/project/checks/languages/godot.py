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
UID_HEADER = re.compile(r'^(?:\[gd_\w+\b[^\]\n]*?\s)?uid="(uid://\w+)"', re.MULTILINE)
EXT_RESOURCE = re.compile(r"^\[ext_resource\b([^\]\n]*)\]", re.MULTILINE)
ATTRIBUTE = re.compile(r'(\w+)="([^"]*)"')
AUTOLOAD_SECTION = re.compile(
    r"^\[autoload\]\s*$(.*?)(?=^\[|\Z)", re.MULTILINE | re.DOTALL
)
AUTOLOAD = re.compile(r'^(\w+)="\*?([^"]+)"', re.MULTILINE)


@functools.cache
def uid_paths(files: tuple[str, ...]) -> dict[str, str]:
    paths = {}
    for file in files:
        if file.endswith(".uid"):
            uid = (source.read(file) or "").strip()
            if uid:
                paths[uid] = file.removesuffix(".uid")
        elif file.endswith((".tscn", ".tres", ".import")):
            match = UID_HEADER.search(source.read(file) or "")
            if match:
                paths[match.group(1)] = file.removesuffix(".import")
    return paths


def resource_path(path: str, reference: str, files: tuple[str, ...]) -> str | None:
    if reference.startswith("uid://"):
        return uid_paths(files).get(reference)
    if reference.startswith("res://"):
        return reference.removeprefix("res://")
    return (PurePosixPath(path).parent / reference).as_posix()


@functools.cache
def global_names(files: tuple[str, ...]) -> dict[str, str]:
    names = {}
    for file in files:
        if file.endswith(".gd"):
            for match in CLASS_NAME.finditer(source.read(file) or ""):
                names[match.group(1)] = file
        elif file == "project.godot":
            for section in AUTOLOAD_SECTION.finditer(source.read(file) or ""):
                for match in AUTOLOAD.finditer(section.group(1)):
                    target = resource_path(file, match.group(2), files)
                    if target:
                        names[match.group(1)] = target
    return names


def gdscript_imports(path: str, text: str, files: tuple[str, ...]):
    scanned = source.scan(text, GDSCRIPT)
    found = []
    for match in RESOURCE.finditer(scanned.code()):
        target = resource_path(path, match.group(1) or match.group(2), files)
        if target:
            found.append((source.line_of(text, match.start()), target))
    bare = scanned.bare()
    for name, file in global_names(files).items():
        if file != path:
            for match in re.finditer(rf"\b{name}\b", bare):
                found.append((source.line_of(text, match.start()), file))
    return found


def resource_imports(path: str, text: str, files: tuple[str, ...]):
    found = []
    for match in EXT_RESOURCE.finditer(text):
        attributes = dict(ATTRIBUTE.findall(match.group(1)))
        target = uid_paths(files).get(attributes.get("uid", "")) or (
            resource_path(path, attributes["path"], files)
            if "path" in attributes
            else None
        )
        if target:
            found.append((source.line_of(text, match.start()), target))
    return found


IMPORTS = {
    "*.gd": gdscript_imports,
    "*.tscn": resource_imports,
    "*.tres": resource_imports,
}
