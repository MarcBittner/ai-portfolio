from sandbox_lifecycle import repos


def test_banner_is_sanitized():
    assert repos.sanitize_banner("<script>alert(1)</script> Hi!") == "scriptalert1script Hi!"
    assert repos.sanitize_banner("") == "Welcome back"
    assert len(repos.sanitize_banner("x" * 500)) == 60


def test_lock_resolution():
    ok, rows = repos.resolve_lock("markupsafe==2.1.5\n# c\nfastjsonx==9.9.9\n")
    assert not ok
    assert [r["found"] for r in rows] == [True, False]
    assert repos.resolve_lock(repos.LOCK)[0]


def test_every_job_patch_is_valid_python():
    for job in repos.JOBS:
        for name, text in repos.agent_patch(job.id, "Hello", "/x/secret", 9).items():
            if name.endswith(".py"):
                compile(text, name, "exec")
