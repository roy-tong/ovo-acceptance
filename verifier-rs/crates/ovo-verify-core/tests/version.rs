//! The verifier's version must be the package version it is equivalent to.
//!
//! A release here means one specific claim: *this binary answers exactly what
//! `ovo-lab` X answers*. Two numbers that drift apart would make that claim
//! unreadable — a `0.1.0` binary next to a `0.4.1` package says nothing about
//! which Python behaviour it reproduces, and the release workflow tags one
//! version, not two.
//!
//! So the Cargo version is not free to be chosen: it tracks `setup.py`. This
//! test is the thing that keeps it honest, because a convention in a README has
//! never stopped anyone from bumping one file and forgetting the other.

use std::path::PathBuf;

/// The version declared by the Python package at the repository root.
fn package_version() -> String {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../setup.py")
        .canonicalize()
        .expect("setup.py must exist three levels above the crate");
    let text = std::fs::read_to_string(&path).expect("setup.py must be readable");
    let start = text
        .find("version=\"")
        .expect("setup.py must declare version=\"…\"")
        + "version=\"".len();
    let rest = &text[start..];
    let end = rest.find('"').expect("the version literal must be closed");
    rest[..end].to_string()
}

#[test]
fn cargo_version_matches_the_python_package() {
    let package = package_version();
    let ours = env!("CARGO_PKG_VERSION");
    assert_eq!(
        ours, package,
        "verifier-rs is version {ours} but the ovo-lab package is {package}; \
         a verifier release claims byte-identical answers to one specific \
         package version, so the two must be bumped together"
    );
}
