#!/usr/bin/env python3
"""Vulnerable dependencies, reported for a coding agent, with a baseline of accepted advisories.

Uses the auditors the toolchains already ship (no install):
  --npm DIR       npm audit (package-lock.json); also reads pnpm/npm-v6 "advisories" JSON
  --dotnet PATH   dotnet list <sln|proj> package --vulnerable --include-transitive --format json
Other ecosystems: run their own auditor as a separate sensor (pip-audit, cargo audit,
govulncheck, osv-scanner for pubspec.lock/go.sum/Cargo.lock/composer.lock/…).

  python3 .harness/tools/deps_audit.py --npm frontend --dotnet backend/App.slnx
  python3 .harness/tools/deps_audit.py ... --write-baseline   (human decision: accept current findings)

Prints one line per finding: `<manifest>: <package> <version> <SEVERITY> <advisory> <title> → fix`,
then `deps-audit new=N accepted=M` . Only findings at --min-severity or above that are not in the
baseline (".harness/baseline.json" → "deps-audit") block.
Exit codes: 0 nothing new, 1 new findings, 3 could not check (auditor missing, offline, bad output).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HARNESS = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("HARNESS_ROOT") or HARNESS.parent).resolve()
BASELINE = HARNESS / "baseline.json"
ORDER = ["info", "low", "moderate", "high", "critical"]   # npm and NuGet names; "medium" = moderate
Finding = Dict[str, str]


class CouldNotCheck(Exception):
    pass


def rank(sev: str) -> int:
    s = (sev or "").lower()
    s = "moderate" if s == "medium" else s
    return ORDER.index(s) if s in ORDER else 0


def run(cmd: List[str], cwd: Path, timeout: int = 300) -> Tuple[int, str, str]:
    if not shutil.which(cmd[0]):
        raise CouldNotCheck(f"{cmd[0]} not found on PATH")
    try:
        p = subprocess.run(cmd, cwd=str(cwd), timeout=timeout, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        raise CouldNotCheck(f"timed out after {timeout}s: {' '.join(cmd)}")
    return p.returncode, p.stdout, p.stderr


def rel(p: Path) -> str:
    try:
        return os.path.relpath(str(p.resolve()), str(ROOT))
    except ValueError:
        return str(p)


def advisory_id(url: str, fallback: Any) -> str:
    tail = (url or "").rstrip("/").rsplit("/", 1)[-1]
    return tail if tail.upper().startswith(("GHSA-", "CVE-")) else str(fallback or url or "?")


def audit_npm(folder: str, include_dev: bool) -> List[Finding]:
    cwd = (ROOT / folder).resolve()
    if not (cwd / "package-lock.json").exists() and not (cwd / "npm-shrinkwrap.json").exists():
        raise CouldNotCheck(f"{rel(cwd)}: no package-lock.json (npm audit needs one)")
    cmd = ["npm", "audit", "--json"] + ([] if include_dev else ["--omit=dev"])
    code, out, err = run(cmd, cwd)
    try:
        data = json.loads(out or "{}")
    except ValueError:
        raise CouldNotCheck(f"npm audit in {rel(cwd)} returned no JSON (exit {code}): {err.strip()[:200]}")
    if data.get("error"):
        raise CouldNotCheck(f"npm audit in {rel(cwd)}: {data['error'].get('summary', data['error'])}")
    manifest = rel(cwd / "package-lock.json")
    found: List[Finding] = []
    for name, v in (data.get("vulnerabilities") or {}).items():          # npm 7+
        fix = v.get("fixAvailable")
        if isinstance(fix, dict):
            fix_txt = f"npm install {fix.get('name')}@{fix.get('version')}" + (
                " (semver-major: check breaking changes)" if fix.get("isSemVerMajor") else "")
        else:
            fix_txt = "npm audit fix" if fix else "no fix released — replace or remove the dependency"
        for via in v.get("via", []):
            if not isinstance(via, dict):
                continue  # transitive pointer to another entry, reported there
            found.append({"manifest": manifest, "package": name, "version": f"(affected {v.get('range', '?')})",
                          "severity": via.get("severity", v.get("severity", "")),
                          "id": advisory_id(via.get("url", ""), via.get("source")),
                          "title": via.get("title", ""), "fix": fix_txt})
    for adv in (data.get("advisories") or {}).values():                   # npm 6 / pnpm
        found.append({"manifest": manifest, "package": adv.get("module_name", "?"),
                      "version": adv.get("vulnerable_versions", "?"), "severity": adv.get("severity", ""),
                      "id": advisory_id(adv.get("url", ""), adv.get("github_advisory_id") or adv.get("id")),
                      "title": adv.get("title", ""),
                      "fix": f"upgrade to {adv.get('patched_versions')}" if adv.get("patched_versions") else "no fix"})
    return found


def audit_dotnet(target: str) -> List[Finding]:
    path = (ROOT / target).resolve()
    cmd = ["dotnet", "list", str(path), "package", "--vulnerable", "--include-transitive", "--format", "json"]
    code, out, err = run(cmd, path if path.is_dir() else path.parent, timeout=600)
    try:
        data = json.loads(out[out.index("{"):] if "{" in out else "{}")
    except ValueError:
        raise CouldNotCheck(f"dotnet list package returned no JSON (exit {code}): {(err or out).strip()[:200]}")
    if code != 0 and not data.get("projects"):
        raise CouldNotCheck(f"dotnet list package failed (exit {code}): {(err or out).strip()[:200]}")
    found: List[Finding] = []
    for proj in data.get("projects", []):
        manifest = rel(Path(proj.get("path", target)))
        for fw in proj.get("frameworks", []) or []:
            for kind in ("topLevelPackages", "transitivePackages"):
                for pkg in fw.get(kind, []) or []:
                    for vuln in pkg.get("vulnerabilities", []) or []:
                        found.append({
                            "manifest": manifest, "package": pkg.get("id", "?"),
                            "version": pkg.get("resolvedVersion", "?"),
                            "severity": vuln.get("severity", ""),
                            "id": advisory_id(vuln.get("advisoryurl", ""), vuln.get("advisoryurl")),
                            "title": "transitive" if kind == "transitivePackages" else "direct",
                            "fix": ("upgrade the package (dotnet list package --outdated shows newer versions)"
                                    if kind == "topLevelPackages" else
                                    "upgrade the direct dependency that brings it in, or pin a fixed version "
                                    "in Directory.Packages.props")})
    return found


def key(f: Finding) -> str:
    return f"{f['id']}@{f['package']}"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--npm", action="append", default=[], metavar="DIR")
    ap.add_argument("--dotnet", action="append", default=[], metavar="SLN_OR_PROJECT")
    ap.add_argument("--min-severity", default="high", choices=["low", "moderate", "high", "critical"])
    ap.add_argument("--include-dev", action="store_true", help="npm: include devDependencies")
    ap.add_argument("--write-baseline", action="store_true")
    args = ap.parse_args(argv)
    if not args.npm and not args.dotnet:
        ap.error("give at least one --npm or --dotnet")

    findings: List[Finding] = []
    problems: List[str] = []
    for folder in args.npm:
        try:
            findings += audit_npm(folder, args.include_dev)
        except CouldNotCheck as exc:
            problems.append(str(exc))
    for target in args.dotnet:
        try:
            findings += audit_dotnet(target)
        except CouldNotCheck as exc:
            problems.append(str(exc))
    findings = [f for f in findings if rank(f["severity"]) >= rank(args.min_severity)]
    unique: Dict[str, Finding] = {}
    for f in findings:
        unique.setdefault(f"{key(f)}|{f['manifest']}", f)
    findings = sorted(unique.values(), key=lambda f: (-rank(f["severity"]), f["package"]))

    try:
        data = json.loads(BASELINE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if args.write_baseline:
        if problems:
            print("DEPS AUDIT COULD NOT CHECK: " + "; ".join(problems))
            return 3
        data["deps-audit"] = {"accepted": sorted({key(f) for f in findings})}
        BASELINE.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"deps-audit baseline: {len(data['deps-audit']['accepted'])} accepted finding(s)")
        return 0

    accepted = set((data.get("deps-audit") or {}).get("accepted", []))
    new = [f for f in findings if key(f) not in accepted]
    known = [f for f in findings if key(f) in accepted]
    for f in new:
        print(f"{f['manifest']}: {f['package']} {f['version']} {f['severity'].upper()} {f['id']} "
              f"{f['title']} → fix: {f['fix']}")
    if known:
        print(f"  {len(known)} known finding(s) accepted in the baseline (not blocking): "
              + ", ".join(sorted({key(f) for f in known}))[:400])
    if new:
        print("→ Upgrade to a fixed version or remove the dependency. Do not add advisories to the "
              "baseline yourself; if no fix exists, say so in your answer.")
    for p in problems:
        print(f"DEPS AUDIT COULD NOT CHECK: {p}")
    print(f"deps-audit new={len(new)} accepted={len(known)} min_severity={args.min_severity}")
    if new:
        return 1
    return 3 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
