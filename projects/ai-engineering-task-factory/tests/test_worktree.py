from factory import worktree
from factory.tasks import BY_ID, REPO


def test_build_never_mutates_the_base_repo():
    before = dict(REPO)
    files = worktree.build([("src/pager.py", "x = 1\n")])
    assert files["src/pager.py"] == "x = 1\n" and before == REPO


def test_tests_run_the_patched_code():
    bad, good = BY_ID["T1"]["attempts"]
    assert worktree.run_tests(worktree.build(bad), "tests/test_pager.py")[0] is False
    assert worktree.run_tests(worktree.build(good), "tests/test_pager.py") == (True, "2 passed")
    assert worktree.run_tests(dict(REPO), "tests/test_pager.py")[0] is False


def test_sandbox_blocks_unlisted_imports():
    files = worktree.build([("src/pager.py", "import subprocess\n")])
    ok, msg = worktree.run_tests(files, "tests/test_pager.py")
    assert ok is False and "not allowed" in msg


def test_lint_rules():
    assert worktree.lint({"a.py": "import os\n"}, "a.py")[1].startswith("lint failed: F401")
    assert worktree.lint({"a.py": "try:\n    pass\nexcept:\n    pass\n"}, "a.py")[0] is False
    assert worktree.lint({"a.py": "def f(:\n"}, "a.py")[1].startswith("lint failed: E999")
    assert worktree.lint({"a.py": "import os\nprint(os.name)\n"}, "a.py") == (True, "lint ok")
    assert worktree.lint({"r.txt": "x"}, "r.txt")[0] is True


def test_review_rejects_each_class_of_bad_diff():
    scope = ["src/pager.py"]
    assert "empty" in worktree.review(dict(REPO), scope)[1]
    assert "tests it has to pass" in worktree.review(worktree.build([("tests/test_pager.py", "x\n")]), scope)[1]
    assert "outside the ticket scope" in worktree.review(worktree.build([("src/cli.py", "x = 1\n")]), scope)[1]
    assert "too large" in worktree.review(worktree.build([("src/pager.py", "x = 1\n" * 60)]), scope)[1]
    ok, msg = worktree.review(worktree.build(BY_ID["T1"]["attempts"][1]), scope)
    assert ok and msg.startswith("approve")


def test_diff_shows_only_changed_files():
    d = worktree.diff(worktree.build(BY_ID["T8"]["attempts"][0]))
    assert "b/src/retry.py" in d and "pager" not in d
