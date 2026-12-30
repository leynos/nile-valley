"""Recognize static infrastructure commands and reserved module locations."""

import ast
import re
from pathlib import PurePosixPath

TOOLS = {"helm", "kind", "podman", "kubectl"}
ENTRY_POINTS = {"scripts", "bin", "infra", "deploy", ".github", "tools"}
SHELL = re.compile(
    r"(?:^|[;&|]|run:|then |do )\s*[@+-]?(?:exec\s+|env\s+)?(?:[\w.-]+=\S+\s+)*"
    r"(?:/[\w./-]+/)?(?:kind|helm|podman|kubectl|\$\((?:KIND|HELM|PODMAN|KUBECTL)\))(?=\s|$)",
    re.MULTILINE,
)
OPERATOR = re.compile(
    r"^\s*(?:apiVersion:\s*['\"]?(?:postgresql\.cnpg\.io|hyperspike\.io)/"
    r"|(?:name|group):\s*['\"]?(?:[\w.-]+\.)?(?:postgresql\.cnpg\.io|hyperspike\.io)\b"
    r"|image:\s*['\"]?\S*(?:cloudnative-pg|valkey-operator))",
    re.MULTILINE,
)


def _consumer_owned(path: PurePosixPath) -> bool:
    """Preserve documentation and test trees, including Wildside fixtures."""
    return bool(
        {"docs", "tests", "unittests", "test"} & set(path.parts)
    ) or path.name.startswith("test_")


def scope(path: PurePosixPath) -> str | None:
    """Return a policy class or exclude application-owned tests and docs."""
    if _consumer_owned(path):
        return None
    if path.suffix in {".yaml", ".yml"}:
        return "manifest"
    if path.name == "Makefile" or path.suffix == ".mk":
        return "shell"
    if path.suffix == ".py" and {"local_k8s", "local_k3d", "khufu"} & set(path.parts):
        return "module"
    if path.parts[0] in ENTRY_POINTS:
        return {".py": "python", ".sh": "shell", ".bash": "shell"}.get(path.suffix)
    return None


def _executable(expression: ast.expr) -> bool:
    """Recognize a fixed executable in an argv list or command lookup."""
    if isinstance(expression, (ast.List, ast.Tuple)) and expression.elts:
        expression = expression.elts[0]
    if not isinstance(expression, ast.Constant) or not isinstance(
        expression.value, str
    ):
        return False
    return PurePosixPath(expression.value).name in TOOLS or bool(
        SHELL.search(expression.value)
    )


def _invokes(node: ast.AST) -> bool:
    """Check subprocess-style calls and Plumbum executable selections."""
    if isinstance(node, ast.Subscript):
        return (
            isinstance(node.value, ast.Name)
            and node.value.id == "local"
            and _executable(node.slice)
        )
    if isinstance(node, ast.Call) and node.args:
        name = ast.unparse(node.func).split(".")[-1]
        return name in {
            "run",
            "Popen",
            "call",
            "check_call",
            "check_output",
            "execvp",
        } and _executable(node.args[0])
    return False


def classify(category: str, text: str) -> str | None:
    """Report one primary finding per file, never the source line."""
    if category == "module":
        return "module"
    if category == "python":
        return "command" if any(map(_invokes, ast.walk(ast.parse(text)))) else None
    if category == "manifest" and OPERATOR.search(text):
        return "operator"
    return "command" if SHELL.search(text) else None
