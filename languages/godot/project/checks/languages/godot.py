import posixpath
import re

import source

LEXERS = {
    "*.gdshader": "glsl",
    "*.gdshaderinc": "glsl",
    ".gdformatrc": "yaml",
    ".gdlintrc": "yaml",
}
SUPPRESSIONS = {
    "gdscript": [r"\bgdlint\s*:\s*(ignore|disable)", r"@warning_ignore\w*\s*\("]
}
DOCSTRING_OWNERS = {"func"}
SKIP = [
    "addons/",
    "project.godot",
    "*.tscn",
    "*.tres",
    "*.import",
    "*.uid",
    ".gdtoolkit-constraints.txt",
]

RESOURCE = re.compile(r"""\b(?:preload|load|extends)\s*\(?\s*["']([^"']+)["']""")


def gdscript_imports(path: str, text: str):
    for match in RESOURCE.finditer(source.code(text, "gdscript", keep_strings=True)):
        reference = match.group(1)
        if reference.startswith("res://"):
            yield source.line_of(text, match.start()), reference.removeprefix("res://")
        elif not reference.startswith("uid://"):
            yield (
                source.line_of(text, match.start()),
                posixpath.join(posixpath.dirname(path), reference),
            )


IMPORTS = {"*.gd": gdscript_imports}
