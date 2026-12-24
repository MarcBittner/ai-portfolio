use lossmap_core::check::{check, Decision, Verdict};
use lossmap_core::model::{thousands, Loss};
use lossmap_core::report::{Design, Outcome, Report, Searcher};
use std::path::Path;
use std::process::{Command, ExitCode};
use std::time::Instant;

const HELP: &str = "lossmap: what one stolen key can cost

  lossmap report [--file lossmap.toml] [--plan plan.json] [--json]
      One row for each key, every pair with a loss, and the smallest sets of up to three keys.
  lossmap attack KEY [KEY ...] [--file ...] [--plan ...] [--json]
      The shortest attack with these keys together.
  lossmap check --base main [--file ...] [--plan ...] [--json]
      Compares the files here with the same files in a git revision.
      Or name the old files: --base-file old.toml --base-plan old.json
      Exit code 0: passes. 1: a person must agree. 2: blocked, or the files cannot be read.

  --plan is the output of: terraform show -json tfplan > plan.json
  Without --plan, plan.json is read if it is there.";

struct Options {
    words: Vec<String>,
    file: String,
    plan: Option<String>,
    base: Option<String>,
    base_file: Option<String>,
    base_plan: Option<String>,
    json: bool,
}

fn options() -> Result<Options, String> {
    let mut o = Options { words: vec![], file: "lossmap.toml".into(), plan: None, base: None, base_file: None, base_plan: None, json: false };
    let mut args = std::env::args().skip(1);
    while let Some(a) = args.next() {
        let mut value = || args.next().ok_or(format!("{a} needs a value"));
        match a.as_str() {
            "--file" => o.file = value()?,
            "--plan" => o.plan = Some(value()?),
            "--base" => o.base = Some(value()?),
            "--base-file" => o.base_file = Some(value()?),
            "--base-plan" => o.base_plan = Some(value()?),
            "--json" => o.json = true,
            "--help" | "-h" => o.words.insert(0, "help".into()),
            _ if a.starts_with('-') => return Err(format!("unknown option {a}")),
            _ => o.words.push(a),
        }
    }
    if o.plan.is_none() && Path::new("plan.json").exists() {
        o.plan = Some("plan.json".into());
    }
    Ok(o)
}

fn read(path: &str) -> Result<String, String> {
    std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))
}

/// The file as it was in a git revision; None if it was not there.
fn read_at(revision: &str, path: &str) -> Result<Option<String>, String> {
    let git = |args: &[&str]| Command::new("git").args(args).output().map_err(|e| format!("git: {e}"));
    let known = git(&["rev-parse", "--verify", "--quiet", "--end-of-options", &format!("{revision}^{{commit}}")])?;
    if !known.status.success() {
        return Err(format!("git does not know the revision \"{revision}\". In CI, fetch it first"));
    }
    let commit = String::from_utf8_lossy(&known.stdout).trim().to_string();
    if Path::new(path).is_absolute() {
        return Err("with --base, name files relative to this folder".into());
    }
    let shown = git(&["show", &format!("{commit}:./{path}")])?;
    Ok(shown.status.success().then(|| String::from_utf8_lossy(&shown.stdout).into_owned()))
}

fn design(o: &Options) -> Result<Design, String> {
    let plan = o.plan.as_deref().map(read).transpose()?;
    Design::read(&read(&o.file)?, plan.as_deref())
}

fn print_steps(outcome: &Outcome) {
    for s in &outcome.steps {
        let n = s.n.map_or("  *".to_string(), |n| format!("{n:>3}"));
        println!("  {n}  {:>5}  {}", s.at, s.text);
        println!("              {}. Loss so far: {}", s.rule, s.loss_so_far);
    }
    println!("  Loss: {}. {}", outcome.loss, outcome.ends);
}

fn print_notes(notes: &[String]) {
    if !notes.is_empty() {
        println!("\nRead as allowed, because it is not understood or not known yet:");
        notes.iter().for_each(|n| println!("  {n}"));
    }
}

fn print_report(r: &Report, ms: u128) {
    println!("{}\n", r.sentence);
    for row in &r.rows {
        println!("{:<26} {:>12}  {}", row.unit.title, row.outcome.loss.to_string(), row.outcome.ends);
        println!("{:<26} {:>12}  holder: {}; may {}", "", "", row.unit.holder, row.may.join("; "));
        for s in &row.unit.signers {
            let from = if s.from_outside.is_empty() { String::new() } else { format!(" (enters as {})", s.from_outside.join(", ")) };
            println!("{:<26} {:>12}  can sign: {}{from}: {}", "", "", s.name, s.how.join(" | "));
        }
    }
    println!("\nPairs that cost more than each key alone:");
    let alone = |id: &str| r.rows.iter().find(|x| x.unit.id == id).map_or(Loss::ZERO, |x| x.outcome.loss);
    for p in r.pairs.iter().filter(|p| p.outcome.loss > alone(&p.a).max(alone(&p.b))) {
        println!("  {:<40} {:>12}  {}", format!("{} + {}", p.a, p.b), p.outcome.loss.to_string(), p.outcome.ends);
    }
    println!("\nSmallest sets of up to {} keys that make a token without a bond:", r.tried_up_to);
    r.smallest_sets.iter().for_each(|s| println!("  {}", s.join(" + ")));
    if r.smallest_sets.is_empty() {
        println!("  none");
    }
    print_notes(&r.read_as_allowed);
    println!("\nWithin this description, up to {} hours. {} states in {} searches, {ms} ms.", r.hours, thousands(r.states), r.searches);
}

fn print_decision(d: &Decision) {
    println!("{}", match d.verdict {
        Verdict::Pass => "PASS",
        Verdict::Person => "A PERSON MUST AGREE",
        Verdict::Blocked => "BLOCKED",
    });
    d.reasons.iter().for_each(|r| println!("- {r}"));
    if let Some(a) = &d.attack {
        println!("\nThe attack with: {}", a.stolen.join(" + "));
        print_steps(&a.outcome);
    }
    print_notes(&d.read_as_allowed);
}

fn run() -> Result<u8, String> {
    let o = options()?;
    match o.words.first().map(String::as_str) {
        Some("report") => {
            let start = Instant::now();
            let report = design(&o)?.report(3)?;
            if o.json {
                println!("{}", serde_json::to_string_pretty(&report).map_err(|e| e.to_string())?);
            } else {
                print_report(&report, start.elapsed().as_millis());
            }
            Ok(0)
        }
        Some("attack") if o.words.len() > 1 => {
            let d = design(&o)?;
            let mut ids = Vec::new();
            for name in &o.words[1..] {
                let unit = d.units.iter().find(|u| u.id == *name).or_else(|| d.units.iter().find(|u| u.names.contains(name)));
                ids.push(unit.ok_or_else(|| format!("no key named \"{name}\""))?.id.as_str());
            }
            let outcome = d.attack(&mut Searcher::default(), &ids)?;
            if o.json {
                println!("{}", serde_json::to_string_pretty(&outcome).map_err(|e| e.to_string())?);
            } else {
                print_steps(&outcome);
            }
            Ok(0)
        }
        Some("check") => {
            let head_text = read(&o.file)?;
            let head = design(&o)?;
            let (base_text, base_plan) = match (&o.base, &o.base_file) {
                (Some(revision), None) => {
                    let plan = match &o.plan {
                        Some(p) => read_at(revision, p)?,
                        None => None,
                    };
                    (read_at(revision, &o.file)?, plan)
                }
                (None, Some(file)) => (Some(read(file)?), o.base_plan.as_deref().map(read).transpose()?),
                _ => return Err("check needs --base REVISION or --base-file FILE".into()),
            };
            let Some(base_text) = base_text else {
                println!("A PERSON MUST AGREE\n- {} is new, so there is nothing to compare with", o.file);
                return Ok(1);
            };
            let base = Design::read(&base_text, base_plan.as_deref()).map_err(|e| format!("the base: {e}"))?;
            let decision = check(&base, &head, base_text != head_text)?;
            if o.json {
                println!("{}", serde_json::to_string_pretty(&decision).map_err(|e| e.to_string())?);
            } else {
                print_decision(&decision);
            }
            Ok(decision.exit_code)
        }
        _ => {
            println!("{HELP}");
            Ok(if o.words.first().is_some_and(|w| w == "help") { 0 } else { 2 })
        }
    }
}

fn main() -> ExitCode {
    match run() {
        Ok(code) => ExitCode::from(code),
        // The gate stays shut when it cannot read what it should judge.
        Err(e) => {
            eprintln!("lossmap: {e}");
            ExitCode::from(2)
        }
    }
}
