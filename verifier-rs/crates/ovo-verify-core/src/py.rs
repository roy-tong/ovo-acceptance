//! Python-semantics compatibility helpers.
//!
//! The Rust verifier must reproduce the Python implementation byte for byte,
//! including where Python's string and number semantics differ from Rust's.
//! Every helper here exists because a naive Rust equivalent diverges; each one
//! carries the divergence it closes.

use serde_json::Value;

/// Python `str.isspace()` set.
///
/// Rust's `char::is_whitespace` omits U+001C..U+001F, which Python's
/// `str.strip()` does strip. Documents are user-supplied, so a control
/// character in an id would otherwise take a different branch.
fn is_py_space(ch: char) -> bool {
    matches!(
        ch,
        '\u{0009}'..='\u{000D}'
            | '\u{001C}'..='\u{001F}'
            | '\u{0020}'
            | '\u{0085}'
            | '\u{00A0}'
            | '\u{1680}'
            | '\u{2000}'..='\u{200A}'
            | '\u{2028}'
            | '\u{2029}'
            | '\u{202F}'
            | '\u{205F}'
            | '\u{3000}'
    )
}

/// Python `str.strip()` with no arguments.
pub fn strip(text: &str) -> &str {
    text.trim_matches(is_py_space)
}

/// Python truthiness of `str(value or "").strip()`.
pub fn is_blank(text: Option<&Value>) -> bool {
    match text {
        Some(Value::String(value)) => strip(value).is_empty(),
        _ => true,
    }
}

/// Python `len(str)` counts code points, `str::len` counts bytes.
pub fn char_len(text: &str) -> usize {
    text.chars().count()
}

/// Python `str(value or "")` for the values the validator feeds through it.
pub fn as_str(value: Option<&Value>) -> String {
    match value {
        None => String::new(),
        // Python `str(None)` is "None", not "". Callers that want Python's
        // `str(value or "")` go through [`str_or_empty`], which checks
        // truthiness first and so never reaches this arm with a null.
        Some(Value::Null) => "None".to_string(),
        Some(Value::String(text)) => text.clone(),
        Some(Value::Bool(true)) => "True".to_string(),
        Some(Value::Bool(false)) => "False".to_string(),
        Some(Value::Number(number)) => num_repr(number),
        Some(other) => py_repr(other),
    }
}

/// Python `%r` for the value kinds that reach an error message.
///
/// Messages embed `%r`, and the two implementations must produce identical
/// text, so this mirrors `repr()` rather than any Rust debug format.
pub fn py_repr(value: &Value) -> String {
    match value {
        Value::Null => "None".to_string(),
        Value::Bool(true) => "True".to_string(),
        Value::Bool(false) => "False".to_string(),
        Value::Number(number) => num_repr(number),
        Value::String(text) => repr_str(text),
        Value::Array(items) => {
            let parts: Vec<String> = items.iter().map(py_repr).collect();
            format!("[{}]", parts.join(", "))
        }
        Value::Object(map) => {
            let parts: Vec<String> = map
                .iter()
                .map(|(key, item)| format!("{}: {}", repr_str(key), py_repr(item)))
                .collect();
            format!("{{{}}}", parts.join(", "))
        }
    }
}

/// Python `repr(str)`.
///
/// CPython picks single quotes unless the text holds a `'` and no `"`.
pub fn repr_str(text: &str) -> String {
    let quote = if text.contains('\'') && !text.contains('"') {
        '"'
    } else {
        '\''
    };
    let mut out = String::with_capacity(text.len() + 2);
    out.push(quote);
    for ch in text.chars() {
        match ch {
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c == quote => {
                out.push('\\');
                out.push(c);
            }
            c if (c as u32) < 0x20 || c as u32 == 0x7F => {
                out.push_str(&format!("\\x{:02x}", c as u32));
            }
            c => out.push(c),
        }
    }
    out.push(quote);
    out
}

/// Python `isinstance(value, int)` — `true`/`false` are not integers.
pub fn is_int(value: &Value) -> bool {
    match value {
        Value::Number(number) => number.is_i64() || number.is_u64(),
        _ => false,
    }
}

/// Python `isinstance(value, (int, float))` — booleans are excluded.
pub fn is_number(value: &Value) -> bool {
    matches!(value, Value::Number(_))
}

/// Python truthiness of a JSON value, including the absent case.
///
/// `None`, `False`, `0`, `0.0`, `""`, `[]` and `{}` are all falsy, which is
/// what the `x or []` and `if x:` idioms throughout the Python rely on.
pub fn truthy(value: Option<&Value>) -> bool {
    match value {
        None | Some(Value::Null) => false,
        Some(Value::Bool(flag)) => *flag,
        Some(Value::Number(number)) => number.as_f64().map(|value| value != 0.0).unwrap_or(true),
        Some(Value::String(text)) => !text.is_empty(),
        Some(Value::Array(items)) => !items.is_empty(),
        Some(Value::Object(map)) => !map.is_empty(),
    }
}

/// Python `str(value or "")`.
///
/// Falsy values become the empty string — so `0`, `False` and `[]` all render
/// as `""`, which `as_str` alone would not do.
pub fn str_or_empty(value: Option<&Value>) -> String {
    if truthy(value) {
        as_str(value)
    } else {
        String::new()
    }
}

/// Python `repr(int)` / `repr(float)` — what `%r`, `%s` and `json.dumps` print.
pub fn num_repr(number: &serde_json::Number) -> String {
    match (number.is_i64(), number.is_u64(), number.as_f64()) {
        (true, _, _) | (_, true, _) => number.to_string(),
        (_, _, Some(value)) => float_repr(value),
        _ => number.to_string(),
    }
}

/// Python `repr(float)`.
///
/// `serde_json` and Python both print the shortest round-tripping digits, but
/// they disagree on when to use exponent notation (`1e300` vs `1e+300`), and
/// the experiment design fingerprint hashes a serialised document — so the
/// digits have to match, not merely the value.
pub fn float_repr(value: f64) -> String {
    if value == 0.0 {
        return if value.is_sign_negative() {
            "-0.0"
        } else {
            "0.0"
        }
        .to_string();
    }
    if value.is_nan() {
        return "nan".to_string();
    }
    if value.is_infinite() {
        return if value > 0.0 { "inf" } else { "-inf" }.to_string();
    }

    let debug = format!("{value:?}");
    let (negative, body) = match debug.strip_prefix('-') {
        Some(rest) => (true, rest),
        None => (false, debug.as_str()),
    };

    let (mantissa, exponent) = match body.split_once(['e', 'E']) {
        Some((left, right)) => (left, right.parse::<i32>().unwrap_or(0)),
        None => (body, 0),
    };
    let (integer_part, fraction_part) = match mantissa.split_once('.') {
        Some((left, right)) => (left, right),
        None => (mantissa, ""),
    };

    let raw: String = format!("{integer_part}{fraction_part}");
    let first_significant = raw.find(|ch| ch != '0').unwrap_or(raw.len());
    if first_significant == raw.len() {
        return if negative { "-0.0" } else { "0.0" }.to_string();
    }
    let digits = raw[first_significant..].trim_end_matches('0');
    let digits = if digits.is_empty() { "0" } else { digits };
    let decpt = integer_part.len() as i32 + exponent - first_significant as i32;

    let mut out = String::new();
    if negative {
        out.push('-');
    }
    if decpt > -4 && decpt <= 16 {
        if decpt <= 0 {
            out.push_str("0.");
            for _ in 0..(-decpt) {
                out.push('0');
            }
            out.push_str(digits);
        } else if decpt as usize >= digits.len() {
            out.push_str(digits);
            for _ in 0..(decpt as usize - digits.len()) {
                out.push('0');
            }
            out.push_str(".0");
        } else {
            out.push_str(&digits[..decpt as usize]);
            out.push('.');
            out.push_str(&digits[decpt as usize..]);
        }
    } else {
        out.push(digits.as_bytes()[0] as char);
        if digits.len() > 1 {
            out.push('.');
            out.push_str(&digits[1..]);
        }
        let exponent = decpt - 1;
        out.push('e');
        out.push(if exponent < 0 { '-' } else { '+' });
        out.push_str(&format!("{:02}", exponent.abs()));
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn strip_matches_python_whitespace_set() {
        assert_eq!(strip("  a \n"), "a");
        // U+001C is stripped by Python but is not `char::is_whitespace`.
        assert_eq!(strip("\u{001c}a\u{001f}"), "a");
    }

    #[test]
    fn repr_switches_quotes_like_python() {
        assert_eq!(repr_str("plain"), "'plain'");
        assert_eq!(repr_str("it's"), "\"it's\"");
        assert_eq!(repr_str("it's \"x\""), "'it\\'s \"x\"'");
        assert_eq!(repr_str("a\nb"), "'a\\nb'");
    }

    #[test]
    fn repr_covers_json_values() {
        assert_eq!(py_repr(&json!(null)), "None");
        assert_eq!(py_repr(&json!(true)), "True");
        assert_eq!(py_repr(&json!([1, "a"])), "[1, 'a']");
    }

    #[test]
    fn float_repr_matches_python() {
        // Values taken from CPython 3.11 `repr()`.
        for (value, expected) in [
            (1.0, "1.0"),
            (0.1, "0.1"),
            (0.025, "0.025"),
            (2.5, "2.5"),
            (100000.0, "100000.0"),
            (1e15, "1000000000000000.0"),
            (1e16, "1e+16"),
            (1.5e16, "1.5e+16"),
            (1e-5, "1e-05"),
            (0.0001, "0.0001"),
            (1.5e-7, "1.5e-07"),
            (1e300, "1e+300"),
            (-0.0, "-0.0"),
            (-1.25, "-1.25"),
        ] {
            assert_eq!(float_repr(value), expected, "value {value:e}");
        }
    }

    #[test]
    fn truthiness_matches_python() {
        assert!(!truthy(None));
        assert!(!truthy(Some(&json!(null))));
        assert!(!truthy(Some(&json!(false))));
        assert!(!truthy(Some(&json!(0))));
        assert!(!truthy(Some(&json!(""))));
        assert!(!truthy(Some(&json!([]))));
        assert!(!truthy(Some(&json!({}))));
        assert!(truthy(Some(&json!("0"))));
        assert!(truthy(Some(&json!([0]))));
    }

    #[test]
    fn num_repr_keeps_integers_exact() {
        assert_eq!(num_repr(json!(30).as_number().unwrap()), "30");
        assert_eq!(num_repr(json!(1.0).as_number().unwrap()), "1.0");
    }
}
