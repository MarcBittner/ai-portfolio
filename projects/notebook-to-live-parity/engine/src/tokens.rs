//! Two word splitters. The model was trained on the notebook's; the first port used the other.

/// The notebook's rule, `[a-z0-9]+(?:-[a-z0-9]+)*`: a hyphen inside a word keeps it whole.
pub fn notebook(text: &str) -> Vec<String> {
    let lower = text.to_lowercase();
    let chars: Vec<char> = lower.chars().collect();
    let word = |c: Option<&char>| c.is_some_and(|c| c.is_ascii_lowercase() || c.is_ascii_digit());
    let mut out = Vec::new();
    let mut current = String::new();
    for (i, c) in chars.iter().enumerate() {
        let joins = *c == '-' && !current.is_empty() && word(chars.get(i + 1));
        if word(Some(c)) || joins {
            current.push(*c);
        } else if !current.is_empty() {
            out.push(std::mem::take(&mut current));
        }
    }
    if !current.is_empty() {
        out.push(current);
    }
    out
}

/// The first port: any character that is not a letter or digit ends the word.
pub fn first_port(text: &str) -> Vec<String> {
    text.to_lowercase()
        .split(|c: char| !(c.is_ascii_lowercase() || c.is_ascii_digit()))
        .filter(|w| !w.is_empty())
        .map(str::to_string)
        .collect()
}
