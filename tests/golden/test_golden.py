"""Golden-file conformance tests for the YOG fact extractors.

The JSON files in this directory are the extractor contract; see
tests/golden/README.md. Golden files are owned by the leads: extractor
authors must not edit them.

Extractor authors implement:

    integrations/extractors/sql/extract_sql.py     -> extract_sql(text, id="q1")
    integrations/extractors/shell/extract_shell.py -> extract_shell(text, id="c1")

Both return a list of strings, one fact per string ("fact pred(term, ...)").
While a module does not exist yet its tests are SKIPPED, so CI stays green
from day one.

Run:  python -m pytest tests/golden -q
  or: python tests/golden/test_golden.py
"""

import difflib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# A fact line must be: fact <ns>_<name>(<id>, <term>...) where every term is a
# bare lowercase identifier, an integer, true/false, or a quoted string that
# contains no quote, backslash, semicolon or newline.
FACT_RE = re.compile(
    r'^fact (?:sql|sh)_[a-z0-9_]+\([a-z][a-z0-9_]*'
    r'(?:, (?:-?\d+|true|false|[a-z][a-z0-9_]*|"[^"\\\n;]*"))*\)$'
)


def _load_cases(fname):
    with open(os.path.join(HERE, fname), encoding="utf-8") as fh:
        return json.load(fh)


_specs = {spec["extractor"]: spec for spec in
          (_load_cases("sql_cases.json"), _load_cases("shell_cases.json"))}
SQL, SHELL = _specs["sql"], _specs["shell"]

_extractor_cache = {}


def _well_formed(spec):
    """Validate the golden file itself: schema, fact shape, fail-closed shape."""
    problems = []
    ns, cid = spec["namespace"], spec["id"]
    prefix = "fact %s_" % ns
    fail_closed = "fact %s_parsed(%s, false)" % (ns, cid)
    for case in spec["cases"]:
        label = case.get("name", "<unnamed>")
        if not isinstance(case.get("input"), str):
            problems.append("%s: 'input' must be a string" % label)
        repeat = case.get("repeat")
        if repeat is not None and (not isinstance(repeat, int) or repeat < 1):
            problems.append("%s: 'repeat' must be an int >= 1" % label)
        expected = case.get("expected")
        if (not isinstance(expected, list) or not expected
                or not all(isinstance(f, str) for f in expected)):
            problems.append("%s: 'expected' must be a non-empty list of strings" % label)
            continue
        for fact in expected:
            if not FACT_RE.match(fact):
                problems.append("%s: malformed fact %r" % (label, fact))
            elif not fact.startswith(prefix):
                problems.append("%s: fact %r is outside the %s_ namespace"
                                % (label, fact, ns))
        if fail_closed in expected and len(expected) != 1:
            problems.append("%s: a parsed=false result must be exactly one fact" % label)
        for bad in case.get("forbid", []):
            if not isinstance(bad, str):
                problems.append("%s: 'forbid' entries must be strings" % label)
    return problems


def _load_extractor(spec):
    """Return (extract_fn, to_context_or_None), or None if not implemented yet.

    A missing module file means "not implemented yet" (skip). A module that
    exists but is broken or missing the function is a real failure.
    """
    key = spec["extractor"]
    if key in _extractor_cache:
        return _extractor_cache[key]
    path = os.path.join(ROOT, *spec["module"].split("/"))
    if not os.path.isfile(path):
        _extractor_cache[key] = None
        return None
    mod_spec = importlib.util.spec_from_file_location(
        "yog_golden_%s_extractor" % key, path)
    module = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(module)  # import errors surface as real failures
    fn = getattr(module, spec["function"], None)
    if not callable(fn):
        raise AssertionError(
            "%s exists but does not define %s(text, id)"
            % (spec["module"], spec["function"]))
    _extractor_cache[key] = (fn, getattr(module, "to_context", None))
    return _extractor_cache[key]


def _check_case(spec, case, fn, to_context):
    cid = spec["id"]
    text = case["input"] * case.get("repeat", 1)
    got = fn(text, cid)
    expected = case["expected"]
    assert isinstance(got, list) and all(isinstance(f, str) for f in got), (
        "%s: extractor must return a list of strings, got %r"
        % (case["name"], type(got).__name__))
    assert got == expected, (
        "%s: facts do not match the golden file\n%s"
        % (case["name"], "\n".join(difflib.unified_diff(
            expected, got, fromfile="expected", tofile="got", lineterm=""))))
    for bad in case.get("forbid", []):
        assert not any(bad in f for f in got), (
            "%s: injected text leaked into a fact: %r" % (case["name"], bad))
    again = fn(text, cid)
    assert again == got, "%s: extractor is not deterministic" % case["name"]
    if to_context is not None:
        assert to_context(got) == "; ".join(got), (
            "%s: to_context() must join facts with '; '" % case["name"])


@pytest.mark.parametrize("spec_key", ["sql", "shell"])
def test_golden_files_are_well_formed(spec_key):
    problems = _well_formed(_specs[spec_key])
    assert not problems, "golden file problems:\n" + "\n".join(problems)


@pytest.mark.parametrize("case", SQL["cases"], ids=lambda c: c["name"])
def test_sql_golden(case):
    extractor = _load_extractor(SQL)
    if extractor is None:
        pytest.skip("%s does not exist yet (task owned by Ma)" % SQL["module"])
    _check_case(SQL, case, extractor[0], extractor[1])


@pytest.mark.parametrize("case", SHELL["cases"], ids=lambda c: c["name"])
def test_shell_golden(case):
    extractor = _load_extractor(SHELL)
    if extractor is None:
        pytest.skip("%s does not exist yet (task owned by Te)" % SHELL["module"])
    _check_case(SHELL, case, extractor[0], extractor[1])


def _find_yogc():
    exe = shutil.which("yogc")
    if exe:
        return exe
    for sub in (os.path.join("yog", "build-release"), os.path.join("yog", "build")):
        for name in ("yogc.exe", "yogc"):
            candidate = os.path.join(ROOT, sub, name)
            if os.path.isfile(candidate):
                return candidate
    return None


@pytest.mark.parametrize("spec_key", ["sql", "shell"])
def test_facts_pass_yogc_validate(spec_key):
    """Every emitted fact, taken together, must be a valid YOG policy."""
    spec = _specs[spec_key]
    extractor = _load_extractor(spec)
    if extractor is None:
        pytest.skip("%s does not exist yet" % spec["module"])
    yogc = _find_yogc()
    if yogc is None:
        pytest.skip("yogc not found (build it or put it on PATH)")
    fn, _ = extractor
    fail_closed = "fact %s_parsed(%s, false)" % (spec["namespace"], spec["id"])
    lines = []
    for case in spec["cases"]:
        if fail_closed in case["expected"]:
            continue  # single-fact fail-closed output; covered by the cases above
        lines.extend(fn(case["input"] * case.get("repeat", 1), spec["id"]))
    fd, policy = tempfile.mkstemp(suffix=".yog", text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        proc = subprocess.run([yogc, "validate", policy],
                              capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0, (
            "yogc validate rejected extracted facts (exit %d):\n%s\n%s"
            % (proc.returncode, proc.stdout, proc.stderr))
    finally:
        os.unlink(policy)


def main():
    passed = failed = skipped = 0
    for spec in (SQL, SHELL):
        print("== %s ==" % spec["module"])
        try:
            extractor = _load_extractor(spec)
        except AssertionError as exc:
            print("FAIL: %s" % exc)
            failed += 1
            continue
        if extractor is None:
            print("SKIP: module does not exist yet")
            skipped += 1
            continue
        for case in spec["cases"]:
            try:
                _check_case(spec, case, extractor[0], extractor[1])
                print("PASS: %s" % case["name"])
                passed += 1
            except AssertionError as exc:
                print("FAIL: %s" % exc)
                failed += 1
    for spec_key in ("sql", "shell"):
        problems = _well_formed(_specs[spec_key])
        if problems:
            failed += 1
            print("FAIL: %s_cases.json is not well-formed:\n%s"
                  % (spec_key, "\n".join(problems)))
        else:
            passed += 1
            print("PASS: %s_cases.json is well-formed" % spec_key)
    print("\n%d passed, %d failed, %d skipped" % (passed, failed, skipped))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
