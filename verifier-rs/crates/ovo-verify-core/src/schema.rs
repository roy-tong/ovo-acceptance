//! The JSON-Schema subset the contracts use, ported from `model._walk`.
//!
//! Supported keywords: type / const / enum / minLength / pattern / minItems /
//! items / required / additionalProperties / properties / minimum. A full
//! JSON-Schema engine would answer differently on `oneOf`, `$ref` and friends,
//! which the contracts never use — so this stays a faithful port, not a
//! general validator.

use crate::py;
use serde_json::Value;
use std::collections::HashMap;
use std::sync::{Mutex, OnceLock};

/// One validation finding: `code` / `path` / `message`, exactly as Python emits.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Finding {
    pub code: String,
    pub path: String,
    pub message: String,
}

impl Finding {
    pub fn new(code: &str, path: impl Into<String>, message: impl Into<String>) -> Self {
        Self {
            code: code.to_string(),
            path: path.into(),
            message: message.into(),
        }
    }

    pub fn to_json(&self) -> Value {
        serde_json::json!({
            "code": self.code,
            "path": self.path,
            "message": self.message,
        })
    }
}

fn regex_cache() -> &'static Mutex<HashMap<String, regex_lite::Regex>> {
    static CACHE: OnceLock<Mutex<HashMap<String, regex_lite::Regex>>> = OnceLock::new();
    CACHE.get_or_init(|| Mutex::new(HashMap::new()))
}

/// Python `re.search(pattern, value)`.
///
/// Patterns come from our own embedded contracts, all of which parse. A pattern
/// that somehow does not is treated as "no match" rather than panicking: a
/// broken schema is a bug in this crate, not a verdict about the document, and
/// the conformance corpus would catch it long before a user saw it.
fn pattern_search(pattern: &str, value: &str) -> bool {
    let mut cache = match regex_cache().lock() {
        Ok(guard) => guard,
        Err(poisoned) => poisoned.into_inner(),
    };
    if let Some(regex) = cache.get(pattern) {
        return regex.is_match(value);
    }
    match regex_lite::Regex::new(pattern) {
        Ok(regex) => {
            let matched = regex.is_match(value);
            cache.insert(pattern.to_string(), regex);
            matched
        }
        Err(_) => false,
    }
}

/// Python `type(value).__name__`.
fn py_type_name(value: &Value) -> &'static str {
    match value {
        Value::Null => "NoneType",
        Value::Bool(_) => "bool",
        Value::Number(number) => {
            if number.is_i64() || number.is_u64() {
                "int"
            } else {
                "float"
            }
        }
        Value::String(_) => "str",
        Value::Array(_) => "list",
        Value::Object(_) => "dict",
    }
}

fn type_ok(value: &Value, expected: &str) -> bool {
    match expected {
        "object" => value.is_object(),
        "array" => value.is_array(),
        "string" => value.is_string(),
        "integer" => py::is_int(value),
        "number" => py::is_number(value),
        "boolean" => value.is_boolean(),
        "null" => value.is_null(),
        _ => true,
    }
}

/// Python `value == other` for JSON values.
///
/// `serde_json` distinguishes `1` from `1.0` and `true` from `1`; Python does
/// not. `const` and `enum` compare with `==`, so this matters.
pub fn py_eq(left: &Value, right: &Value) -> bool {
    match (left, right) {
        (Value::Number(a), Value::Number(b)) => {
            let x = a.as_f64().unwrap_or(f64::NAN);
            let y = b.as_f64().unwrap_or(f64::NAN);
            x == y
        }
        (Value::Bool(a), Value::Number(b)) => b
            .as_f64()
            .map(|v| if *a { 1.0 } else { 0.0 } == v)
            .unwrap_or(false),
        (Value::Number(a), Value::Bool(b)) => a
            .as_f64()
            .map(|v| v == if *b { 1.0 } else { 0.0 })
            .unwrap_or(false),
        (Value::Array(a), Value::Array(b)) => {
            a.len() == b.len() && a.iter().zip(b.iter()).all(|(x, y)| py_eq(x, y))
        }
        (Value::Object(a), Value::Object(b)) => {
            a.len() == b.len()
                && a.iter().all(|(key, value)| {
                    b.get(key).map(|other| py_eq(value, other)).unwrap_or(false)
                })
        }
        _ => left == right,
    }
}

fn join(path: &str, key: &str) -> String {
    if path.is_empty() {
        key.to_string()
    } else {
        format!("{path}.{key}")
    }
}

fn at_root(path: &str) -> &str {
    if path.is_empty() {
        "$"
    } else {
        path
    }
}

/// Python `str(item)` for enum members in the error text (no quoting).
fn py_str(value: &Value) -> String {
    match value {
        Value::String(text) => text.clone(),
        other => py::py_repr(other),
    }
}

/// The recursive walk, ported line for line from `model._walk`.
pub fn walk(value: &Value, schema: &Value, path: &str, findings: &mut Vec<Finding>) {
    let Some(schema) = schema.as_object() else {
        return;
    };

    let invalid_type = match schema.get("type") {
        Some(Value::String(expected)) if !type_ok(value, expected) => Some(expected.clone()),
        Some(Value::Array(expected))
            if !expected.iter().any(|item| match item {
                Value::String(name) => type_ok(value, name),
                _ => true,
            }) =>
        {
            Some(py::py_repr(&Value::Array(expected.clone())))
        }
        _ => None,
    };
    if let Some(expected) = invalid_type {
        findings.push(Finding::new(
            "TYPE",
            at_root(path),
            format!("expected {expected}, got {}", py_type_name(value)),
        ));
        return;
    }

    if let Some(expected) = schema.get("const") {
        if !py_eq(value, expected) {
            findings.push(Finding::new(
                "CONST",
                at_root(path),
                format!("must equal {}", py::py_repr(expected)),
            ));
        }
    }

    if let Some(Value::Array(allowed)) = schema.get("enum") {
        if !allowed.iter().any(|item| py_eq(value, item)) {
            let listed: Vec<String> = allowed.iter().map(py_str).collect();
            findings.push(Finding::new(
                "ENUM",
                at_root(path),
                format!(
                    "must be one of: {} (got {})",
                    listed.join(", "),
                    py::py_repr(value)
                ),
            ));
        }
    }

    if let Some(text) = value.as_str() {
        if let Some(min_length) = schema.get("minLength").and_then(as_i64) {
            if py::char_len(py::strip(text)) < min_length as usize {
                findings.push(Finding::new(
                    "MIN_LENGTH",
                    at_root(path),
                    format!("must be at least {min_length} non-space characters"),
                ));
            }
        }
        if let Some(Value::String(pattern)) = schema.get("pattern") {
            if !pattern_search(pattern, text) {
                findings.push(Finding::new(
                    "PATTERN",
                    at_root(path),
                    format!("does not match {pattern}"),
                ));
            }
        }
    }

    if let Some(items) = value.as_array() {
        if let Some(min_items) = schema.get("minItems").and_then(as_i64) {
            if items.len() < min_items as usize {
                findings.push(Finding::new(
                    "MIN_ITEMS",
                    at_root(path),
                    format!("needs at least {min_items} item(s)"),
                ));
            }
        }
        if let Some(item_schema) = schema.get("items").filter(|value| value.is_object()) {
            for (index, item) in items.iter().enumerate() {
                walk(
                    item,
                    item_schema,
                    &format!("{}[{index}]", at_root(path)),
                    findings,
                );
            }
        }
    }

    if let Some(object) = value.as_object() {
        if let Some(Value::Array(required)) = schema.get("required") {
            for key in required.iter().filter_map(Value::as_str) {
                if !object.contains_key(key) {
                    findings.push(Finding::new(
                        "REQUIRED",
                        join(path, key),
                        "missing required field",
                    ));
                }
            }
        }
        let properties = schema.get("properties").and_then(Value::as_object);
        if schema.get("additionalProperties") == Some(&Value::Bool(false)) {
            for key in object.keys() {
                let known = properties.map(|map| map.contains_key(key)).unwrap_or(false);
                if !known {
                    findings.push(Finding::new(
                        "UNKNOWN_FIELD",
                        join(path, key),
                        "field is not part of this contract",
                    ));
                }
            }
        }
        if let Some(properties) = properties {
            for (key, sub_schema) in properties {
                if let Some(child) = object.get(key) {
                    walk(child, sub_schema, &join(path, key), findings);
                }
            }
        }
    }

    if let Some(minimum) = schema.get("minimum") {
        if py::is_number(value) {
            let actual = value.as_f64().unwrap_or(f64::NAN);
            let floor = minimum.as_f64().unwrap_or(f64::NAN);
            if actual < floor {
                findings.push(Finding::new(
                    "MINIMUM",
                    at_root(path),
                    format!("must be >= {}", minimum),
                ));
            }
        }
    }
}

fn as_i64(value: &Value) -> Option<i64> {
    match value {
        Value::Number(number) => number.as_i64(),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn codes(findings: &[Finding]) -> Vec<(&str, &str)> {
        findings
            .iter()
            .map(|item| (item.code.as_str(), item.path.as_str()))
            .collect()
    }

    #[test]
    fn type_error_stops_the_walk() {
        let schema = json!({"type": "object", "required": ["a"]});
        let mut findings = Vec::new();
        walk(&json!("text"), &schema, "", &mut findings);
        assert_eq!(codes(&findings), vec![("TYPE", "$")]);
        assert_eq!(findings[0].message, "expected object, got str");
    }

    #[test]
    fn required_and_unknown_fields() {
        let schema = json!({
            "type": "object",
            "required": ["a", "b"],
            "additionalProperties": false,
            "properties": {"a": {"type": "string"}},
        });
        let mut findings = Vec::new();
        walk(&json!({"a": "x", "c": 1}), &schema, "", &mut findings);
        assert_eq!(
            codes(&findings),
            vec![("REQUIRED", "b"), ("UNKNOWN_FIELD", "c")]
        );
    }

    #[test]
    fn enum_message_matches_python_formatting() {
        let schema = json!({"enum": ["PASS", "FAIL"]});
        let mut findings = Vec::new();
        walk(&json!("MAYBE"), &schema, "", &mut findings);
        assert_eq!(
            findings[0].message,
            "must be one of: PASS, FAIL (got 'MAYBE')"
        );
    }

    #[test]
    fn integer_type_excludes_floats() {
        let schema = json!({"type": "integer"});
        let mut findings = Vec::new();
        walk(&json!(1.0), &schema, "", &mut findings);
        assert_eq!(findings[0].code, "TYPE");
        assert_eq!(findings[0].message, "expected integer, got float");
    }

    #[test]
    fn const_compares_numerically() {
        let schema = json!({"const": 1});
        let mut findings = Vec::new();
        walk(&json!(1.0), &schema, "", &mut findings);
        assert!(findings.is_empty(), "python treats 1 and 1.0 as equal");
    }
}
