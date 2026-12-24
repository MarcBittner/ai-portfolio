//! `lossmap check --base main` in a real git repository: the exit codes a pipeline sees.
use lossmap_core::sample;
use std::path::PathBuf;
use std::process::{Command, Output};

struct Repo(PathBuf);

impl Repo {
    fn new(name: &str) -> Repo {
        let dir = std::env::temp_dir().join(format!("lossmap-gate-{name}-{}", std::process::id()));
        std::fs::remove_dir_all(&dir).ok();
        std::fs::create_dir_all(&dir).unwrap();
        let repo = Repo(dir);
        repo.git(&["init", "-q", "-b", "main"]);
        repo.write("lossmap.toml", sample::DESCRIPTION);
        repo.write("plan.json", sample::FIXED);
        repo.git(&["add", "."]);
        repo.git(&["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "base"]);
        repo
    }
    fn git(&self, args: &[&str]) {
        assert!(Command::new("git").args(args).current_dir(&self.0).status().unwrap().success());
    }
    fn write(&self, name: &str, text: &str) {
        std::fs::write(self.0.join(name), text).unwrap();
    }
    fn lossmap(&self, args: &[&str]) -> Output {
        Command::new(env!("CARGO_BIN_EXE_lossmap")).args(args).current_dir(&self.0).output().unwrap()
    }
}

impl Drop for Repo {
    fn drop(&mut self) {
        std::fs::remove_dir_all(&self.0).ok();
    }
}

#[test]
fn the_five_changes_give_their_exit_codes() {
    let repo = Repo::new("five");
    let mut codes = Vec::new();
    for change in sample::CHANGES {
        repo.write("plan.json", change.plan);
        let out = repo.lossmap(&["check", "--base", "main", "--json"]);
        let answer: serde_json::Value = serde_json::from_slice(&out.stdout).unwrap();
        assert_eq!(answer["exit_code"].as_i64(), out.status.code().map(i64::from));
        let steps = answer.pointer("/attack/steps").and_then(|s| s.as_array()).map_or(0, Vec::len);
        assert_eq!(steps > 0, out.status.code() != Some(0), "a refusal comes with the attack");
        codes.push(out.status.code().unwrap());
    }
    assert_eq!(codes, [2, 2, 2, 1, 0]);
}

#[test]
fn the_description_is_for_people_to_change() {
    let repo = Repo::new("description");
    repo.write("lossmap.toml", &sample::DESCRIPTION.replace("keys_needed = 2", "keys_needed = 1"));
    assert_eq!(repo.lossmap(&["check", "--base", "main"]).status.code(), Some(1));
}

#[test]
fn the_gate_stays_shut_when_it_cannot_read() {
    let repo = Repo::new("shut");
    assert_eq!(repo.lossmap(&["check", "--base", "nowhere"]).status.code(), Some(2));
    repo.write("plan.json", "not a plan");
    assert_eq!(repo.lossmap(&["check", "--base", "main"]).status.code(), Some(2));
    repo.write("lossmap.toml", "[promise]");
    assert_eq!(repo.lossmap(&["check", "--base", "main"]).status.code(), Some(2));
}
