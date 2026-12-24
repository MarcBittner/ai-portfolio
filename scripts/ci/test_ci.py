import importlib.util
import pathlib
import unittest

HERE = pathlib.Path(__file__).parent


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


plan, check = load("plan"), load("check-workflows")
JOB = "on: push\njobs:\n  a:\n    runs-on: {}\n    steps: []\n"


class Workflows(unittest.TestCase):
    def test_self_hosted_passes(self):
        self.assertEqual(check.problems("x.yml", JOB.format("[self-hosted, paradox]")), [])

    def test_hosted_runner_fails(self):
        for label in ("ubuntu-latest", "ubuntu-24.04", "[ubuntu-latest]", "windows-latest", "${{ matrix.os }}"):
            self.assertEqual(len(check.problems("x.yml", JOB.format(label))), 1, label)

    def test_windows_only_where_listed(self):
        text = JOB.replace("  a:", "  framework48:").format("windows-latest")
        self.assertEqual(check.problems("auto-underwriting-ci.yml", text), [])

    def test_fork_triggers_fail(self):
        for trigger in ("pull_request", "pull_request_target", "issue_comment"):
            text = JOB.replace("on: push", f"on:\n  push:\n  {trigger}:").format("[self-hosted, paradox]")
            self.assertEqual(len(check.problems("x.yml", text)), 1, trigger)

    def test_duplicate_job_fails(self):
        text = JOB.format("[self-hosted]") + "  a:\n    runs-on: [self-hosted]\n"
        self.assertIn("duplicate key 'a'", check.problems("x.yml", text)[0])

    def test_projects_ci_takes_no_project_jobs(self):
        self.assertEqual(len(check.problems("projects-ci.yml", JOB.format("[self-hosted]"))), 1)


class Plan(unittest.TestCase):
    def build(self, files, projects=None, own=None):
        read = lambda p, n: files[p][n]
        return plan.build(projects or sorted(files), {p: set(f) for p, f in files.items()}, own or {}, read)

    def test_toolchains(self):
        jobs, notes = self.build({
            "py": {"pyproject.toml": ""},
            "node24": {"package.json": '{"engines": {"node": ">=24"}}'},
            "bun": {"package.json": "{}", "bun.lock": ""},
            "go": {"go.mod": "module x\n\ngo 1.23.1\n"},
            "net": {"tests/A/A.csproj": ""},
            "web": {"pyproject.toml": "", "web/package.json": "{}"},
            "own-steps": {"ci.sh": "# ci-tools: java\n"},
            "dirtest": {"package.json": '{"scripts": {"test": "tsc && node --test dist/tests/"}}'},
            "globtest": {"package.json": '{"scripts": {"test": "node --test dist/test/*.test.js"}}'},
            "pinned": {"ci.sh": "# ci-tools: node=20\n", "package.json": '{"engines": {"node": ">=18"}}'},
        })
        got = {j["name"]: {k: v for k, v in j.items() if k not in ("name", "projects", "sparse")} for j in jobs}
        self.assertEqual(got, {
            "py": {"python": "3.11"}, "node24": {"node": "24"}, "bun": {"node": "22", "bun": True},
            "go": {"go": "1.23"}, "net": {"dotnet": True}, "web": {"python": "3.11", "node": "22"},
            "own-steps": {"java": "21"}, "pinned": {"node": "20"},
            "dirtest": {"node": "20"}, "globtest": {"node": "22"},
        })
        self.assertEqual(notes, [])

    def test_untestable_and_own_workflow_are_named(self):
        jobs, notes = self.build({"page": {"index.html": ""}, "own": {"go.mod": ""}}, own={"own": "own-ci.yml"})
        self.assertEqual(jobs, [])
        self.assertEqual(len(notes), 2)

    def test_parts_cover_every_project_once(self):
        names = [f"p{i}" for i in range(700)]
        parts = [plan.part_of(names, f"{i}/7") for i in range(7)]
        self.assertEqual(sorted(p for part in parts for p in part), sorted(names))
        self.assertEqual(plan.part_of(names, "0/1"), names)
        self.assertEqual(plan.part_of(names, "8/7"), parts[1])

    def test_deleted_project_is_skipped(self):
        self.assertEqual(self.build({"a": {"pyproject.toml": ""}}, ["a", "gone"])[0][0]["projects"], "a")

    def test_large_sets_are_grouped_and_complete(self):
        for n in (1000, 2000, 10000):
            files = {f"p{i}": {"pyproject.toml": ""} if i % 3 else {"package.json": "{}"} for i in range(n)}
            jobs, _ = self.build(files)
            self.assertLessEqual(len(jobs), 200)
            self.assertEqual(sorted(p for j in jobs for p in j["projects"].split()), sorted(files))

class Workspace(unittest.TestCase):
    def test_sparse_checkout_does_not_outlive_its_job(self):
        flows = HERE.parents[1] / ".github" / "workflows"
        plan_job = (flows / "projects-ci.yml").read_text().split("\n  test:\n")[0]
        self.assertIn("run: rm -rf p\n", plan_job)
        repo_checks = (flows / "ci.yml").read_text()
        self.assertLess(repo_checks.index("rm -rf p"), repo_checks.index("actions/checkout"))


if __name__ == "__main__":
    unittest.main()
