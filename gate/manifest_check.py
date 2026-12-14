#!/usr/bin/env python3
"""Check gate/MANIFEST.json for the defects a version manifest is meant to prevent.

 1. an entry with no read_from, which is a claim from nowhere;
 2. an entry marked verified_from_file with neither a sha256 nor an md5;
 3. more than one entry claiming to be the version of record, or any entry claiming it
    that is not section 0;
 4. section 0 naming a version while still carrying the reason it could not be named;
 5. section 0 unresolved while an entry claims the record;
 6. a resolved section 0 with no sha256, or not marked verified_from_file;
 7. a version string that is not N.N.N or UNRESOLVED;
 8. the check list losing one of the seven the gate's README names, or listing a
    diagnostic as a verdict.

Exit 1 on any failure, 0 when clean.

    python3 gate/manifest_check.py [MANIFEST.json] [--prove]
"""
import json
import re
import sys

README_SEVEN = {"DURATION", "LIVE RATIO", "LONGEST FRAME", "NARRATION SYNC",
                "LINE NUMBERS", "PLACEHOLDERS", "MIXED SCRIPT"}
VERSION = re.compile(r"^(\d+\.\d+\.\d+|UNRESOLVED)$")


def check(path):
    doc = json.load(open(path, encoding="utf-8"))
    bad = []
    sections = doc.get("sections") or []
    if not sections:
        bad.append("%s: no sections" % path)

    claimed = []
    for s in sections:
        v = s.get("version", "<none>")
        if not VERSION.match(v):
            bad.append("%s: version %r is not N.N.N or UNRESOLVED" % (path, v))
        if not s.get("read_from"):
            bad.append("%s: %s has no read_from - a claim from nowhere" % (path, v))
        if s.get("verified_from_file") and not (s.get("sha256") or s.get("gate_py_md5")):
            bad.append("%s: %s says verified_from_file with no sha256 and no md5" % (path, v))
        if s.get("claims_record"):
            claimed.append(v)

    if len(claimed) > 1:
        bad.append("%s: %d entries claim to be the version of record: %s" % (path, len(claimed), claimed))

    zero = sections[0] if sections else {}
    zv = zero.get("version")
    if zv != "UNRESOLVED" and zero.get("why"):
        bad.append("%s: section 0 names %s while still carrying the reason it could not be named" % (path, zv))
    if zv == "UNRESOLVED" and claimed:
        bad.append("%s: section 0 is UNRESOLVED and %s claim to be the version of record" % (path, claimed))
    if zv not in ("UNRESOLVED", None):
        if not zero.get("sha256"):
            bad.append("%s: section 0 resolves to %s with no sha256" % (path, zv))
        if not zero.get("verified_from_file"):
            bad.append("%s: section 0 resolves to %s without verified_from_file" % (path, zv))
        if not zero.get("claims_record"):
            bad.append("%s: section 0 resolves to %s but does not set claims_record" % (path, zv))
        if claimed and claimed[0] != zv:
            bad.append("%s: %s claims the record and is not section 0" % (path, claimed[0]))

    checks = set(doc.get("checks") or [])
    diags = set(doc.get("diagnostics") or [])
    missing = README_SEVEN - checks - diags
    if missing:
        bad.append("%s: the check list lost %s, which the gate's README names" % (path, sorted(missing)))
    if diags & checks:
        bad.append("%s: listed as both a verdict and a diagnostic: %s" % (path, sorted(diags & checks)))
    if not diags:
        bad.append("%s: no diagnostics named; MIXED SCRIPT is one on the running gate" % path)
    return bad


def prove():
    """Each planted fault must be caught, by its own rule."""
    import json as _json
    import os
    import tempfile

    def run(doc):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            _json.dump(doc, f)
            tmp = f.name
        try:
            return "\n".join(check(tmp))
        finally:
            os.unlink(tmp)

    ok_checks = sorted((README_SEVEN - {"MIXED SCRIPT"}) | {"SEAM", "SCRIPT MISREAD", "CLIPPED TOKEN", "TERM FORMS"})
    resolved = {"version": "1.1.54", "status": "s", "read_from": "x", "sha256": "a" * 64,
                "verified_from_file": True, "claims_record": True}
    good = {"sections": [dict(resolved)], "checks": ok_checks, "diagnostics": ["MIXED SCRIPT"]}

    a = {"sections": [dict(resolved),
                      {"version": "1.2.3", "status": "s", "read_from": "x", "claims_record": True},
                      {"version": "1.2.5", "status": "s", "read_from": "x", "verified_from_file": True},
                      {"version": "v1.2", "status": "s", "read_from": "x"},
                      {"version": "1.2.6", "status": "s"}],
         "checks": ["DURATION"], "diagnostics": ["MIXED SCRIPT"]}
    b = {"sections": [{"version": "UNRESOLVED", "status": "s", "read_from": "x", "why": "w"},
                      {"version": "1.2.7", "status": "s", "read_from": "x", "claims_record": True}],
         "checks": ok_checks, "diagnostics": ["MIXED SCRIPT"]}
    c = {"sections": [dict(resolved, sha256=None)], "checks": ok_checks, "diagnostics": ["MIXED SCRIPT"]}
    d_ = {"sections": [{"version": "1.0.0", "status": "s", "read_from": "x", "why": "still unresolved",
                        "sha256": "b" * 64, "verified_from_file": True, "claims_record": True}],
          "checks": ok_checks, "diagnostics": ["MIXED SCRIPT"]}
    e = {"sections": [dict(resolved)], "checks": ok_checks + ["MIXED SCRIPT"], "diagnostics": ["MIXED SCRIPT"]}
    text = "\n".join([run(good), run(a), run(b), run(c), run(d_), run(e)])
    cases = [
        ("no read_from", "1.2.6 has no read_from"),
        ("verified with no hash", "no sha256 and no md5"),
        ("two claims of record", "claim to be the version of record"),
        ("bad version string", "is not N.N.N or UNRESOLVED"),
        ("section 0 named while unresolved", "still carrying the reason"),
        ("unresolved beside a claim", "section 0 is UNRESOLVED and"),
        ("resolved with no sha", "with no sha256"),
        ("check list drift", "lost"),
        ("diagnostic as verdict", "both a verdict and a diagnostic"),
    ]
    ok = 0
    for name, needle in cases:
        hit = needle in text
        print(("PASS " if hit else "FAIL ") + name + ("" if hit else "  (no line matched %r)" % needle))
        ok += hit
    if run(good):
        print("FAIL a clean manifest was refused: " + run(good))
        ok = -1
    print("%d/%d planted faults caught" % (ok, len(cases)))
    return 0 if ok == len(cases) else 1


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--prove" in sys.argv:
        sys.exit(prove())
    target = args[0] if args else "gate/MANIFEST.json"
    problems = check(target)
    if problems:
        print("manifest: REFUSED")
        for p in problems:
            print("  " + p)
        sys.exit(1)
    print("manifest: OK - %s" % target)