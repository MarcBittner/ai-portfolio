//! A log in which every line contains the hash of the line before.
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

pub const FIRST: &str = "0000000000000000000000000000000000000000000000000000000000000000";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Line {
    pub n: u64,
    pub hour: String,
    pub who: String,
    pub key: String,
    pub what: String,
    pub decision: String,
    pub before: String,
    pub hash: String,
}

impl Line {
    fn digest(&self) -> String {
        let mut h = Sha256::new();
        let n = self.n.to_string();
        for part in [&n, &self.hour, &self.who, &self.key, &self.what, &self.decision, &self.before] {
            // The length keeps "ab"+"c" and "a"+"bc" apart.
            h.update((part.len() as u64).to_be_bytes());
            h.update(part.as_bytes());
        }
        hex::encode(h.finalize())
    }

    pub fn after(last: Option<&Line>, hour: String, who: String, key: String, what: String, decision: String) -> Line {
        let mut line = Line {
            n: last.map_or(1, |l| l.n + 1),
            hour,
            who,
            key,
            what,
            decision,
            before: last.map_or(FIRST.to_string(), |l| l.hash.clone()),
            hash: String::new(),
        };
        line.hash = line.digest();
        line
    }

    /// Makes the line consistent with itself again, as somebody who rewrites a log would.
    pub fn rehash(&mut self, before: &str) {
        self.before = before.to_string();
        self.hash = self.digest();
    }
}

/// The last line number and hash, as another service wrote it down.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Witness {
    pub n: u64,
    pub hash: String,
}

/// Checks the chain, then compares it with the copies of the last hash kept elsewhere.
pub fn check(text: &str, witnesses: &[Witness]) -> Result<u64, String> {
    let mut before = FIRST.to_string();
    let mut hashes = Vec::new();
    for (i, raw) in text.lines().enumerate() {
        let n = i as u64 + 1;
        let line: Line = serde_json::from_str(raw).map_err(|_| format!("line {n} is not a log line"))?;
        if line.n != n {
            return Err(format!("line {n} is missing or moved: number {} stands in its place", line.n));
        }
        if line.hash != line.digest() {
            return Err(format!("line {n} was changed: its text does not match its hash"));
        }
        if line.before != before {
            return Err(format!("line {n} does not follow line {}: the hash of the line before does not match", n - 1));
        }
        before.clone_from(&line.hash);
        hashes.push(line.hash);
    }
    for w in witnesses {
        match hashes.get((w.n as usize).wrapping_sub(1)) {
            None => return Err(format!("the log ends at line {}, but the custodian wrote down the hash of line {}", hashes.len(), w.n)),
            Some(h) if *h != w.hash => {
                return Err(format!("the lines agree with each other, but line {} has another hash than the custodian wrote down: the log was rewritten", w.n))
            }
            Some(_) => {}
        }
    }
    Ok(hashes.len() as u64)
}
