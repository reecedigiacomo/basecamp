import posixpath
import re

import source

SUPPRESSIONS = {
    "rust": [
        r"#!?\[\s*(allow|expect)\s*\(",
        r"#!?\[\s*cfg_attr\s*\([^\]]*\b(allow|expect)\s*\(",
    ]
}
SKIP = ["Cargo.lock"]

CRATE_PATH = re.compile(r"(?<![\w:$])(?:crate|self|super)(?:\s*::\s*\w+)+")


def module_folder(path: str) -> str:
    module = re.sub(r"/mod$", "", path.removesuffix(".rs"))
    return "src" if module in ("src/lib", "src/main") else module


def rust_imports(path: str, text: str):
    for match in CRATE_PATH.finditer(source.code(text, "rust")):
        segments = re.findall(r"\w+", match.group())
        target = "src" if segments[0] == "crate" else module_folder(path)
        for segment in segments:
            if segment == "super":
                target = posixpath.dirname(target)
            elif segment not in ("crate", "self"):
                target = f"{target}/{segment}"
        yield source.line_of(text, match.start()), target


IMPORTS = {"*.rs": rust_imports}
