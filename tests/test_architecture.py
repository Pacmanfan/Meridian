"""Dependency rules of docs/architecture/01-architecture-overview.md section 1.8,
checked on the import statements of src/meridian."""

import ast
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"


def module_name(path: Path) -> str:
    parts = list(path.relative_to(SRC).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def imports() -> dict[str, set[str]]:
    result = {}
    for path in SRC.rglob("*.py"):
        name = module_name(path)
        found = set()
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                found.add(node.module)
        result[name] = {m for m in found if m == "meridian" or m.startswith("meridian.")}
    return result


class DependencyRulesTest(unittest.TestCase):
    def setUp(self):
        self.graph = imports()

    def violations(self, source_prefix, allowed):
        bad = []
        for module, deps in self.graph.items():
            if module == source_prefix or module.startswith(source_prefix + "."):
                for dep in deps:
                    if not any(dep == a or dep.startswith(a + ".") for a in allowed):
                        bad.append(f"{module} -> {dep}")
        return bad

    def test_platform_depends_on_nothing_above_it(self):
        self.assertEqual(self.violations("meridian.platform", ["meridian.platform"]), [])

    def test_interfaces_use_only_application_services(self):
        self.assertEqual(self.violations("meridian.interfaces",
                                         ["meridian.interfaces", "meridian.data.service", "meridian.platform"]), [])

    def test_provider_adapters_are_reached_only_through_the_service(self):
        bad = []
        for module, deps in self.graph.items():
            if module.startswith("meridian.data.providers") or module == "meridian.data.service":
                continue
            bad += [f"{module} -> {d}" for d in deps if d.startswith("meridian.data.providers")]
        self.assertEqual(bad, [])

    def test_shared_data_modules_do_not_depend_on_a_vendor(self):
        for module in ("meridian.data.archive", "meridian.data.licensing", "meridian.data.provider"):
            self.assertFalse([d for d in self.graph[module] if d.startswith("meridian.data.providers")], module)


if __name__ == "__main__":
    unittest.main()
