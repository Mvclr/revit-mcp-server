import ast
import subprocess
import sys
import trace
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "main.py"
RUNNER_TEST = ROOT / "tests" / "test_runner.py"
SMOKE_TESTS = [
    ROOT / "tests" / "test_init_latency.py",
    ROOT / "tests" / "test_model_info_format.py",
]


def executable_runner_lines():
    tree = ast.parse(MAIN.read_text(encoding="utf-8"), filename=str(MAIN))
    function_names = {
        "close_http_client",
        "parse_transport",
        "run_transport_async",
        "_maybe_print_stdio_hint",
        "main",
    }
    ignored_nodes = (
        ast.arguments,
        ast.arg,
        ast.Load,
        ast.Store,
        ast.Del,
        ast.Constant,
        ast.Name,
        ast.Attribute,
        ast.keyword,
        ast.cmpop,
        ast.operator,
        ast.unaryop,
        ast.boolop,
        ast.expr_context,
        ast.Global,
    )
    lines = set()

    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name not in function_names:
            continue

        for child in ast.walk(node):
            if child is node or isinstance(child, ignored_nodes):
                continue
            if getattr(child, "lineno", None) == node.lineno:
                continue
            if isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant):
                continue
            if hasattr(child, "lineno"):
                lines.add(child.lineno)

    return lines


def run_runner_tests_with_trace():
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.loadTestsFromName("tests.test_runner")
    runner = unittest.TextTestRunner(verbosity=2)
    tracer = trace.Trace(count=True, trace=False)
    result = tracer.runfunc(runner.run, suite)
    if not result.wasSuccessful():
        raise SystemExit(1)
    return tracer.results().counts


def run_smoke_tests():
    for test in SMOKE_TESTS:
        subprocess.run([sys.executable, str(test)], cwd=ROOT, check=True)


def main():
    counts = run_runner_tests_with_trace()
    run_smoke_tests()

    lines = executable_runner_lines()
    covered = {line for filename, line in counts if Path(filename).resolve() == MAIN and line in lines}
    missing = sorted(lines - covered)
    total = len(lines)
    percent = 100.0 if total == 0 else (len(covered) / total) * 100

    print()
    print("Coverage report")
    print("---------------")
    print(f"{MAIN.name}: {len(covered)}/{total} runner lines covered ({percent:.0f}%)")

    if missing:
        print("Missing lines:", ", ".join(str(line) for line in missing))
        raise SystemExit(1)

    print("TOTAL: 100% lines covered")


if __name__ == "__main__":
    main()
