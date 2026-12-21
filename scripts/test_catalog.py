"""Valida autoria, origens públicas, deduplicação e cobertura dos pacotes."""
import json
import subprocess
import unittest
from pathlib import Path
import catalog


class CatalogTest(unittest.TestCase):
    def test_credit(self):
        for author, label in [("OpenAI","openai"), ("OpenAI FDE","openai"),
                              ("OpenAI Codex","openai"), ("OpenAI / Empresa","joint"),
                              ("Higgsfield AI, Inc.","partner"), ("Notion","partner"),
                              ("Creative Production","partner"), ("","unknown")]:
            self.assertEqual(catalog.classification(author),label)

    def test_flags(self):
        self.assertEqual(catalog.lifecycle({}, "> **This repository is deprecated.**"), "legacy")
        self.assertEqual(catalog.lifecycle({"status":"outdated"}), "outdated")
        self.assertEqual(catalog.lifecycle({"deprecated":False}, "Avoid deprecated APIs."), "")
        for entry in json.loads(Path(catalog.DATA).read_text()):
            for loc in entry["loc"]:
                if loc.get("flag"):
                    self.assertTrue(loc["notice"].startswith("https://github.com/"))
                if loc.get("evidence"):
                    self.assertEqual(loc["kind"],"partner")
                    self.assertIn("/commit/",loc["evidence"])

    def test_build(self):
        skills = json.loads(Path(catalog.DATA).read_text())
        report = json.loads(Path(catalog.REPORT).read_text())
        self.assertEqual(len(skills),report["total"])
        self.assertEqual(len(skills),len({(x["n"],x["en"]) for x in skills}))
        self.assertTrue(all(x["pt"] and x["a"] and x["en"] and "status" not in x for x in skills))
        self.assertEqual(len(skills),sum(report["autoria"].values()))
        self.assertEqual(len(skills),len({(x["n"],x["loc"][0]["r"],x["loc"][0]["path"]) for x in skills}))

    def test_coverage(self):
        report = json.loads(Path(catalog.REPORT).read_text())
        data = json.loads(Path(catalog.DATA).read_text())
        for slug, sha in report["revisoes"].items():
            repo = catalog.repo_dir(slug)
            tracked = subprocess.check_output(["git","-C",repo,"ls-tree","-r","--name-only",sha],text=True)
            roots = [k.split(":",1)[1] for k in report["cobertura"] if k.startswith(slug+":")]
            expected = {str(Path(f).parent) for f in tracked.splitlines()
                        if Path(f).name.lower()=="skill.md" and "fixtures" not in Path(f).parts
                        and (slug.startswith("openai/") or any(Path(f).is_relative_to(r) for r in roots))}
            actual = [l["path"] for e in data for l in e["loc"] if l["o"]+"/"+l["r"]==slug]
            self.assertEqual(set(actual),expected,slug+" "+str(expected-set(actual))[:200])
            self.assertEqual(len(actual),len(expected))


if __name__ == "__main__":
    unittest.main()
