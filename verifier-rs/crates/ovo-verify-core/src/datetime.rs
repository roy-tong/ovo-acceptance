//! Instant parsing and ordering, ported from `model._parse_instant`.
//!
//! `datetime.fromisoformat` is not the same function across the Python versions
//! this repository runs on: 3.9 and 3.10 accept a fractional part of exactly 3
//! or 6 digits and raise on anything else, while 3.11+ accepts any count and
//! truncates to microseconds. The package runs on 3.9 here, so this port
//! follows 3.9 — a timestamp Python cannot read must not become an ordering
//! finding in Rust. See `conformance/DIVERGENCES.md`.

use crate::py;
use std::sync::OnceLock;

const DATETIME_PATTERN: &str = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})?$";

fn datetime_regex() -> &'static regex_lite::Regex {
    static RE: OnceLock<regex_lite::Regex> = OnceLock::new();
    RE.get_or_init(|| regex_lite::Regex::new(DATETIME_PATTERN).expect("static pattern"))
}

/// A parsed instant as microseconds since the Unix epoch, already offset-adjusted.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct Instant {
    pub micros: i128,
}

/// Python `datetime.fromisoformat(text.replace("Z", "+00:00"))`, gated by the
/// same `DATETIME_RE` the Python implementation uses.
pub fn parse_instant(text: &str) -> Option<Instant> {
    if !datetime_regex().is_match(text) {
        return None;
    }
    parse_iso(text)
}

/// Whether the text looks like an instant at all (the regex gate alone).
pub fn looks_like_instant(text: &str) -> bool {
    datetime_regex().is_match(text)
}

fn parse_iso(text: &str) -> Option<Instant> {
    let bytes = text.as_bytes();
    if bytes.len() < 19 {
        return None;
    }
    let year: i32 = digits(&text[0..4])? as i32;
    let month: u32 = digits(&text[5..7])?;
    let day: u32 = digits(&text[8..10])?;
    let hour: u32 = digits(&text[11..13])?;
    let minute: u32 = digits(&text[14..16])?;
    let second: u32 = digits(&text[17..19])?;

    if !(1..=12).contains(&month) || day < 1 || day > days_in_month(year, month) {
        return None;
    }
    if hour > 23 || minute > 59 || second > 59 {
        return None;
    }

    let mut rest = &text[19..];
    let mut micros: u32 = 0;
    if let Some(fraction) = rest.strip_prefix('.') {
        let end = fraction
            .find(|ch: char| !ch.is_ascii_digit())
            .unwrap_or(fraction.len());
        let digits_text = &fraction[..end];
        // CPython 3.9's fromisoformat accepts three or six fractional digits
        // and raises on any other count; a timestamp it cannot read yields no
        // instant, so no ordering finding either.
        let padded = match digits_text.len() {
            3 => format!("{digits_text}000"),
            6 => digits_text.to_string(),
            _ => return None,
        };
        micros = padded.parse().ok()?;
        rest = &fraction[end..];
    }

    let offset_seconds: i32 = match rest {
        "" => 0,
        "Z" => 0,
        other => {
            let (sign, body) = match other.as_bytes().first() {
                Some(b'+') => (1, &other[1..]),
                Some(b'-') => (-1, &other[1..]),
                _ => return None,
            };
            if body.len() != 5 || body.as_bytes()[2] != b':' {
                return None;
            }
            let hours: i32 = digits(&body[0..2])? as i32;
            let minutes: i32 = digits(&body[3..5])? as i32;
            if hours > 23 || minutes > 59 {
                return None;
            }
            sign * (hours * 3600 + minutes * 60)
        }
    };

    let days = days_from_civil(year, month, day);
    let seconds =
        days as i128 * 86_400 + hour as i128 * 3600 + minute as i128 * 60 + second as i128
            - offset_seconds as i128;
    Some(Instant {
        micros: seconds * 1_000_000 + micros as i128,
    })
}

fn digits(text: &str) -> Option<u32> {
    if text.is_empty() || !text.bytes().all(|byte| byte.is_ascii_digit()) {
        return None;
    }
    text.parse().ok()
}

fn is_leap(year: i32) -> bool {
    (year % 4 == 0 && year % 100 != 0) || year % 400 == 0
}

fn days_in_month(year: i32, month: u32) -> u32 {
    match month {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 if is_leap(year) => 29,
        2 => 28,
        _ => 0,
    }
}

/// Howard Hinnant's `days_from_civil`: days since 1970-01-01.
fn days_from_civil(year: i32, month: u32, day: u32) -> i64 {
    let year = if month <= 2 { year - 1 } else { year };
    let era = if year >= 0 { year } else { year - 399 } / 400;
    let year_of_era = year - era * 400;
    let month = month as i32;
    let day_of_year =
        (153 * (if month > 2 { month - 3 } else { month + 9 }) + 2) / 5 + day as i32 - 1;
    let day_of_era = year_of_era * 365 + year_of_era / 4 - year_of_era / 100 + day_of_year;
    (era * 146_097 + day_of_era - 719_468) as i64
}

/// Does this key/value pair carry an instant with no timezone?
///
/// Mirrors `time_semantics`: only keys ending in `_at` are inspected.
pub fn is_naive_instant(text: &str) -> bool {
    matches!(parse_iso_naive(text), Some(true))
}

fn parse_iso_naive(text: &str) -> Option<bool> {
    if !looks_like_instant(text) {
        return None;
    }
    parse_instant(text)?;
    let rest = &text[19..];
    let after_fraction = match rest.strip_prefix('.') {
        Some(fraction) => {
            let end = fraction
                .find(|ch: char| !ch.is_ascii_digit())
                .unwrap_or(fraction.len());
            &fraction[end..]
        }
        None => rest,
    };
    Some(after_fraction.is_empty())
}

/// Python `str(value or "").strip()` used by callers that only need a string.
pub fn blank(value: Option<&serde_json::Value>) -> bool {
    py::is_blank(value)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_zulu_and_offsets() {
        let utc = parse_instant("2026-11-30T10:00:00Z").unwrap();
        let plus8 = parse_instant("2026-11-30T18:00:00+08:00").unwrap();
        assert_eq!(utc, plus8);
    }

    #[test]
    fn ordering_none_at_absent() {
        assert_eq!(parse_instant(""), None);
        assert_eq!(parse_instant("2026-11-30"), None);
        assert_eq!(parse_instant("2026-13-01T00:00:00Z"), None);
        assert_eq!(parse_instant("2026-02-30T00:00:00Z"), None);
    }

    #[test]
    fn only_three_or_six_fractional_digits_parse() {
        assert!(parse_instant("2026-11-30T10:00:00.1Z").is_none());
        assert!(parse_instant("2026-11-30T10:00:00.12Z").is_none());
        assert!(parse_instant("2026-11-30T10:00:00.1234Z").is_none());
        assert!(parse_instant("2026-11-30T10:00:00.1234567Z").is_none());
        assert_eq!(
            parse_instant("2026-11-30T10:00:00.123Z"),
            parse_instant("2026-11-30T10:00:00.123000Z")
        );
    }

    #[test]
    fn naive_detection() {
        assert!(is_naive_instant("2026-11-30T10:00:00"));
        assert!(is_naive_instant("2026-11-30T10:00:00.250"));
        assert!(!is_naive_instant("2026-11-30T10:00:00Z"));
        assert!(!is_naive_instant("2026-11-30T10:00:00+08:00"));
    }
}
