//! The one normalisation both conformance tests apply before comparing.
//!
//! A syntax error's message is half the packager's and half the parser's. The
//! packager's half is the protocol — the code, the path, and the sentence that
//! names the file — and must match exactly. The parser's half is not: CPython
//! says `Expecting value: line 1 column 1 (char 0)` where serde says `expected
//! value at line 1 column 1`, and neither wording carries meaning for ovo. So
//! the parser's half becomes `<parse-error>` on both sides.
//!
//! `conformance/generate.py` runs this same rule when it records a vector, so
//! the comparison is between two documents that were normalised identically.
//!
//! Included by both `tests/conformance.rs` and `tests/cli_conformance.rs`
//! rather than compiled twice: one rule, one place to change it.

#![allow(dead_code)]

const PARSE_PLACEHOLDER: &str = "<parse-error>";

/// The trace loader's own failures, which are not the parser's.
///
/// `proof.py` reports `str(exc)` for every trace failure, so a finding's
/// message there is one of three things: the operating system's error, our own
/// "line N is not an object", or the JSON parser's exception. Only the last is
/// the parser's, and only it is replaced.
fn ours(message: &str) -> bool {
    message.starts_with("[Errno ") || is_line_not_object(message)
}

fn is_line_not_object(message: &str) -> bool {
    let Some(rest) = message.strip_prefix("line ") else {
        return false;
    };
    let Some((number, tail)) = rest.split_once(' ') else {
        return false;
    };
    !number.is_empty()
        && number.bytes().all(|byte| byte.is_ascii_digit())
        && tail == "is not an object"
}

/// The replacement for a finding's message, or `None` to leave it alone.
fn replaced(code: &str, message: &str) -> Option<String> {
    if code != "INVALID_JSON" && code != "INVALID_TRACE" {
        return None;
    }
    if let Some((head, _)) = message.split_once("is not valid JSON: ") {
        return Some(format!("{head}is not valid JSON: {PARSE_PLACEHOLDER}"));
    }
    if code == "INVALID_TRACE" && !ours(message) {
        return Some(PARSE_PLACEHOLDER.to_string());
    }
    None
}

/// Apply the rule to every finding in a result document.
pub fn findings(value: &mut serde_json::Value) {
    match value {
        serde_json::Value::Object(map) => {
            let code = map
                .get("code")
                .and_then(serde_json::Value::as_str)
                .unwrap_or_default()
                .to_string();
            if let Some(serde_json::Value::String(message)) = map.get_mut("message") {
                if let Some(replacement) = replaced(&code, message) {
                    *message = replacement;
                }
            }
            for item in map.values_mut() {
                findings(item);
            }
        }
        serde_json::Value::Array(items) => {
            for item in items {
                findings(item);
            }
        }
        _ => {}
    }
}

/// Apply the rule to the printed findings in `stdout`.
///
/// The CLI prints findings one per line as `  [CODE] path: message`, so the
/// same rule applies line by line.
pub fn text(body: &str) -> String {
    let mut out = String::new();
    for (index, line) in body.split('\n').enumerate() {
        if index > 0 {
            out.push('\n');
        }
        out.push_str(&line_replaced(line));
    }
    out
}

fn line_replaced(line: &str) -> String {
    if let Some((head, _)) = line.split_once("is not valid JSON: ") {
        return format!("{head}is not valid JSON: {PARSE_PLACEHOLDER}");
    }
    if let Some((head, message)) = line.split_once("[INVALID_TRACE] trace.jsonl: ") {
        if !ours(message) {
            return format!("{head}[INVALID_TRACE] trace.jsonl: {PARSE_PLACEHOLDER}");
        }
    }
    line.to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keeps_the_packager_prefix() {
        assert_eq!(
            replaced(
                "INVALID_JSON",
                "checks.json is not valid JSON: Expecting value: line 1"
            )
            .unwrap(),
            "checks.json is not valid JSON: <parse-error>"
        );
    }

    #[test]
    fn leaves_packager_only_messages_alone() {
        assert!(replaced("INVALID_JSON", "file not found: bundle.json").is_none());
        assert!(replaced("INVALID_JSON", "must be UTF-8 text").is_none());
        assert!(replaced("SCHEMA", "must be ovo.proof-checks/1").is_none());
    }

    #[test]
    fn replaces_a_bare_trace_syntax_error() {
        assert_eq!(
            replaced("INVALID_TRACE", "Expecting ',' delimiter: line 1 column 23").unwrap(),
            "<parse-error>"
        );
    }

    #[test]
    fn keeps_trace_messages_that_are_ours() {
        assert!(replaced(
            "INVALID_TRACE",
            "[Errno 2] No such file or directory: 'trace.jsonl'"
        )
        .is_none());
        assert!(replaced("INVALID_TRACE", "line 3 is not an object").is_none());
    }

    #[test]
    fn text_rule_matches_the_finding_rule() {
        assert_eq!(
            text("  [INVALID_TRACE] trace.jsonl: Extra data: line 2 column 1\n"),
            "  [INVALID_TRACE] trace.jsonl: <parse-error>\n"
        );
        assert_eq!(
            text("  [INVALID_TRACE] trace.jsonl: [Errno 2] No such file or directory: 'trace.jsonl'\n"),
            "  [INVALID_TRACE] trace.jsonl: [Errno 2] No such file or directory: 'trace.jsonl'\n"
        );
    }
}
