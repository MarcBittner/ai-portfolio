"""Expected times are worked out by hand from the rules: a command every 10 s, self-heal after 5 s,
Git seen after at most 180 s, the autoscaler every 15 s."""

HOUR = 3600
FIX = "kubectl set resources deployment/evidence-intake -c intake --limits=memory=2Gi --requests=memory=2Gi"


def test_self_heal_undoes_the_hotfix_after_five_seconds(ask):
    p = ask("intake-oom")["by_id"]["as-is"]
    assert p["verdict"] == "undone" and p["reliefAt"] == 0
    assert p["undone"]["at"] == 5 and p["undone"]["by"] == "evidence-intake"


def test_pausing_the_app_does_not_help_when_a_parent_app_puts_auto_sync_back(ask):
    # 0 s pause, 5 s the parent restores the policy, 10 s fix, 15 s undone.
    p = ask("intake-oom")["by_id"]["pause-app"]
    assert p["verdict"] == "undone" and p["reliefAt"] == 10 and p["undone"]["at"] == 15
    heal = next(e for e in p["events"] if e["who"] == "prod-root")
    assert heal["at"] == 5 and heal["text"] == "self-heal: auto-sync of evidence-intake is on again"


def test_the_same_pause_works_without_a_parent(ask, run):
    from fixhold import samples
    argo = samples.get("intake-oom")["argo"].split("---")[0].replace("prod-root:argoproj", "evidence-intake:argoproj")
    out = ask("intake-oom", argo=argo)
    assert out["by_id"]["pause-app"]["verdict"] == "holds" and "pause-parent" not in out["by_id"]


def test_pausing_from_the_top_or_holding_the_app_works(ask):
    out = ask("intake-oom")
    top, hold = out["by_id"]["pause-parent"], out["by_id"]["hold-app"]
    assert top["verdict"] == hold["verdict"] == "holds"
    assert top["reliefAt"] == 20 and hold["reliefAt"] == 10
    assert top["parentOff"] > 0 and hold["parentOff"] == 0
    assert out["recommended"] == "hold-app"
    # 740 s merge, 750 s release, and the refresh annotation makes it look at the new commit.
    seen = next(e for e in hold["events"] if "sees the new commit" in e["text"])
    assert seen["at"] == 755 and seen["who"] == "evidence-intake"


def test_a_parent_that_was_not_pasted_is_assumed_to_heal(ask):
    from fixhold import samples
    out = ask("intake-oom", argo=samples.get("intake-oom")["argo"].split("---")[0])
    assert out["by_id"]["pause-app"]["verdict"] == "undone"
    assert any("prod-root" in f["text"] for f in out["findings"])


def test_resuming_before_git_has_the_fix_brings_the_outage_back(run):
    p = run("intake-oom", f"""
argocd app set prod-root --sync-policy none
argocd app set evidence-intake --sync-policy none
{FIX}
argocd app set prod-root --sync-policy automated --self-heal --auto-prune
wait 12m
git merge hotfix
""")
    # 30 s resume, 35 s the parent restores the child, 40 s the child restores 512Mi.
    assert p["verdict"] == "undone" and p["undone"]["at"] == 40
    # wait counts from the 40 s slot: merge at 760 s, seen by Argo CD at 940 s.
    assert p["undone"]["until"] == 940


def test_resuming_right_after_the_merge_still_syncs_the_old_commit(run):
    head = "argocd app set evidence-intake --sync-policy none\n"
    book = f"argocd app set prod-root --sync-policy none\n{head}{FIX}\nwait 12m\ngit merge hotfix\n"
    resume = "argocd app set prod-root --sync-policy automated --self-heal --auto-prune"
    assert run("intake-oom", book + resume)["verdict"] == "undone"
    assert run("intake-oom", book + "argocd app sync evidence-intake\n" + resume)["verdict"] == "holds"


def test_without_self_heal_the_next_merge_in_the_repo_undoes_it(ask):
    p = ask("render-rollback")["by_id"]["as-is"]
    assert p["verdict"] == "undone" and p["undone"]["at"] == 358 * 60 + 180
    out = ask("render-rollback", settings={"nextMergeMinutes": 0, "nextReleaseMinutes": 0})
    assert out["by_id"]["as-is"]["verdict"] == "unrecorded"


def test_a_merge_during_the_review_changes_the_advice(ask):
    assert ask("render-rollback")["recommended"] == "fix-then-git"
    out = ask("render-rollback", settings={"nextMergeMinutes": 4})
    assert out["by_id"]["fix-then-git"]["verdict"] == "undone"
    assert out["recommended"] == "pause-app"


def test_head_already_past_the_last_sync_undoes_it_at_once_even_without_self_heal(ask):
    from fixhold import samples
    argo = samples.get("render-rollback")["argo"] + """status:
  sync: {revision: bbb}
  operationState: {phase: Succeeded, syncResult: {revision: aaa}}
"""
    p = ask("render-rollback", argo=argo)["by_id"]["as-is"]
    assert p["undone"]["at"] == 5
    # The path annotation limits syncs to commits that touch this app.
    annotated = argo.replace("  namespace: argocd\n", "  namespace: argocd\n  annotations:\n"
                             "    argocd.argoproj.io/manifest-generate-paths: .\n", 1)
    p = ask("render-rollback", argo=annotated)["by_id"]["as-is"]
    assert p["undone"]["at"] == 560 * 60 + 180


def test_the_autoscaler_takes_replicas_back_and_the_fix_is_rewritten(ask):
    out = ask("triage-backlog")
    p = out["by_id"]["as-is"]
    assert p["undone"]["at"] == 15 and p["undone"]["by"] == "autoscaler"
    assert out["recommended"] is None
    rewrite = out["rewrite"]["fix"]
    assert '"maxReplicas":14' in rewrite and '"minReplicas":14' in rewrite
    again = ask("triage-backlog", fix=rewrite)
    assert again["recommended"] and again["rewrite"] is None
    book = again["by_id"][again["recommended"]]
    assert any(e["who"] == "autoscaler" and "14" in e["text"] for e in book["events"])


def test_a_freeze_protects_the_hotfix_until_it_ends(ask):
    # 03:12 to 06:00 is 10080 s; Argo CD looks again within 180 s.
    out = ask("case-api-freeze")
    p = out["by_id"]["as-is"]
    assert p["reliefAt"] == 10 and p["undone"]["at"] == 10080 + 180
    assert p["undone"]["latent"] is True
    git = out["by_id"]["git-first"]
    assert git["reliefAt"] >= 10080
    assert out["recommended"] == "fix-then-git" and "app sync" not in out["by_id"]["fix-then-git"]["runbook"]


def test_manual_sync_in_a_freeze_is_refused_unless_the_window_allows_it(ask, run):
    from fixhold import samples
    assert run("case-api-freeze", "argocd app sync case-api")["failed"][0]["reason"].startswith("cannot sync")
    argo = samples.get("case-api-freeze")["argo"].replace("manualSync: false", "manualSync: true")
    git = ask("case-api-freeze", argo=argo)["by_id"]["git-first"]
    assert git["reliefAt"] < 1000


def test_a_config_change_without_a_restart_reaches_no_pod(ask):
    from fixhold import samples
    first_line = samples.get("case-api-freeze")["fix"].splitlines()[0]
    out = ask("case-api-freeze", fix=first_line)
    assert out["by_id"]["as-is"]["verdict"] == "never"
    assert "rollout restart deployment/case-api" in out["rewrite"]["fix"]


def test_an_added_variable_stays_and_argo_cd_never_reports_it(ask):
    out = ask("gateway-env")
    assert out["by_id"]["as-is"]["verdict"] == "unrecorded"
    assert any("Synced" in f["text"] for f in out["findings"])
    assert out["recommended"] == "fix-then-git"


def test_git_first_wins_when_review_is_fast(ask):
    assert ask("intake-oom", settings={"reviewMinutes": 5})["recommended"] == "git-first"
    assert ask("intake-oom", settings={"reviewMinutes": 5, "gainMinutes": 2})["recommended"] == "hold-app"


def test_without_the_alpha_annotation_the_parent_is_paused(ask):
    out = ask("intake-oom", settings={"allowHold": False})
    assert out["recommended"] == "pause-parent" and "8" in out["reason"]


def test_ignored_field_is_overwritten_by_the_next_release_only(ask):
    from fixhold import samples
    s = samples.get("render-rollback")
    rule = ("  ignoreDifferences:\n    - group: apps\n      kind: Deployment\n"
            "      jsonPointers: [/spec/replicas]\n  syncPolicy:")
    argo = s["argo"].replace("  syncPolicy:", rule)
    fix = "kubectl scale deployment/report-render --replicas=9"
    p = ask("render-rollback", argo=argo, fix=fix)["by_id"]["as-is"]
    assert p["undone"]["at"] == 560 * 60 + 180
    argo = argo + "\n    syncOptions: [RespectIgnoreDifferences=true]\n"
    assert ask("render-rollback", argo=argo, fix=fix)["by_id"]["as-is"]["verdict"] == "unrecorded"


def test_rollback_is_refused_while_auto_sync_is_on(run):
    p = run("render-rollback", "argocd app rollback report-render")
    assert "auto-sync is enabled" in p["failed"][0]["reason"]
    p = run("render-rollback", "argocd app set report-render --sync-policy none\nargocd app rollback report-render")
    assert not p["failed"] and p["verdict"] == "unrecorded"


def test_git_and_an_autoscaler_that_both_set_replicas_fight_and_the_run_still_ends(ask):
    from fixhold import samples
    s = samples.get("triage-backlog")
    git = s["git"].replace("spec:\n  selector", "spec:\n  replicas: 3\n  selector", 1)
    out = ask("triage-backlog", git=git)
    assert any("both" in f["text"] for f in out["findings"])


def test_a_plan_that_leaves_auto_sync_off_is_not_done(run):
    p = run("render-rollback", "argocd app set report-render --sync-policy none\n"
            "kubectl rollout undo deployment/report-render\ngit merge hotfix\nargocd app sync report-render")
    assert p["verdict"] == "left-open"
