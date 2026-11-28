#!/usr/bin/env python3
"""Local SonarQube as a sensor for coding agents.

One shared server per machine (Docker / Rancher Desktop), stored in
~/.harness/sonarqube; one Sonar project per analysed part of a repository,
configured in .harness/sonar.json.

  python3 .harness/sonar.py up        start or create the shared server, bootstrap a token
  python3 .harness/sonar.py status    server, credentials and project status
  python3 .harness/sonar.py down      stop the server (data is kept)
  python3 .harness/sonar.py scan [--target ID] [--changed]
                                      analyse, wait for the result, report issues
  python3 .harness/sonar.py issues [--target ID] [--changed]
                                      report issues of the last analysis without scanning
  python3 .harness/sonar.py capabilities
                                      read-only: languages of this repo the server analyses,
                                      metric rules per language, report imports it accepts
  python3 .harness/sonar.py profile [--target ID]
                                      create/update the metrics quality profile (complexity,
                                      size, nesting, coupling, inheritance rules) and assign it
  python3 .harness/sonar.py baseline [--target ID]
                                      record per-function/class metric values and per-file
                                      duplication of the last analysis as accepted debt
  python3 .harness/sonar.py measures [--target ID] [--changed] [--top N]
                                      code metrics overview (size, cyclomatic and cognitive
                                      complexity, duplication, ratings, most complex files)
  python3 .harness/sonar.py mcp [--register --scope user|local]
                                      show or run the SonarQube MCP server registration

`--changed` limits the issue list to files changed in the working tree (what
the agent touched); the summary line still reports the project total.
Metric rules (complexity, size, …) block when a function/class is new over the
limit or worse than its baseline value; duplication blocks when a touched file
has more duplicated lines than its baseline. Other issues block when they sit
on changed lines.

Exit codes: 0 pass, 1 blocking findings, 2 only warnings (changed lines without test coverage,
when `changed_lines_coverage.block` is not set), 3 could not check.
Environment: HARNESS_SONAR_HOME, HARNESS_SONAR_PORT (9000),
HARNESS_SONAR_IMAGE (sonarqube:community), HARNESS_SONAR_TOKEN (override).
Standard library only; Python 3.9+.
"""

from __future__ import annotations

import argparse
import base64
import fnmatch
import json
import os
import re
import secrets
import shutil
import socket
import string
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HARNESS_DIR = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("HARNESS_ROOT") or HARNESS_DIR.parent).resolve()
PROJECT_CONFIG = HARNESS_DIR / "sonar.json"
BASELINE_PATH = HARNESS_DIR / "baseline.json"
HOME = Path(os.environ.get("HARNESS_SONAR_HOME", "~/.harness/sonarqube")).expanduser()
PORT = int(os.environ.get("HARNESS_SONAR_PORT", "9000"))
URL = f"http://127.0.0.1:{PORT}"
IMAGE = os.environ.get("HARNESS_SONAR_IMAGE", "sonarqube:community")
NETWORK = "harness-sonar"
CONTAINER = "harness-sonarqube"
INTERNAL_URL = f"http://{CONTAINER}:9000"
SCANNER_IMAGE = os.environ.get("HARNESS_SONAR_SCANNER_IMAGE", "sonarsource/sonar-scanner-cli")
COMPOSE = HOME / "compose.yml"
CREDS = HOME / "credentials.json"
SEVERITY_ORDER = ["BLOCKER", "CRITICAL", "MAJOR", "MINOR", "INFO"]
IMPACT_TO_SEVERITY = {"BLOCKER": "BLOCKER", "HIGH": "CRITICAL", "MEDIUM": "MAJOR",
                      "LOW": "MINOR", "INFO": "INFO"}

COMPOSE_TEMPLATE = """# Shared local SonarQube for coding-agent harnesses. Created by agent-feedback-sensors-setup.
# Data lives in named volumes; `docker compose -f {compose} down` keeps it,
# `down -v` deletes it (and the admin token in credentials.json stops working).
name: harness-sonarqube
services:
  sonarqube:
    image: {image}
    container_name: {container}
    depends_on: [db]
    environment:
      SONAR_JDBC_URL: jdbc:postgresql://db:5432/sonar
      SONAR_JDBC_USERNAME: sonar
      SONAR_JDBC_PASSWORD: sonar
      # Lets the embedded Elasticsearch start without raising vm.max_map_count in the VM.
      SONAR_SEARCH_JAVAADDITIONALOPTS: "-Dnode.store.allow_mmap=false"
      SONAR_WEB_JAVAOPTS: "-Xmx512m -Xms128m"
      SONAR_CE_JAVAOPTS: "-Xmx768m -Xms128m"
      SONAR_SEARCH_JAVAOPTS: "-Xmx512m -Xms512m"
      SONAR_TELEMETRY_ENABLE: "false"
    ports:
      - "127.0.0.1:{port}:9000"
    volumes:
      - sonarqube_data:/opt/sonarqube/data
      - sonarqube_extensions:/opt/sonarqube/extensions
      - sonarqube_logs:/opt/sonarqube/logs
    mem_limit: 3g
    networks: [harness-sonar]
    restart: "no"
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: sonar
      POSTGRES_PASSWORD: sonar
      POSTGRES_DB: sonar
    volumes:
      - postgresql:/var/lib/postgresql/data
    mem_limit: 512m
    networks: [harness-sonar]
    restart: "no"
networks:
  harness-sonar:
    name: harness-sonar
volumes:
  sonarqube_data:
  sonarqube_extensions:
  sonarqube_logs:
  postgresql:
"""


class CouldNotCheck(Exception):
    pass


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def run(cmd: List[str], cwd: Optional[Path] = None, timeout: int = 1800,
        capture: bool = True, env: Optional[Dict[str, str]] = None) -> Tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, timeout=timeout,
                           stdout=subprocess.PIPE if capture else None,
                           stderr=subprocess.STDOUT if capture else None,
                           env=env)
    except FileNotFoundError:
        return 127, f"command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s: {' '.join(cmd[:3])}"
    out = p.stdout.decode("utf-8", "replace") if capture and p.stdout else ""
    return p.returncode, out


def run_shell(cmd: str, cwd: Path, timeout: int = 1800,
              env: Optional[Dict[str, str]] = None) -> Tuple[int, str]:
    try:
        p = subprocess.run(cmd, shell=True, cwd=str(cwd), timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s: {cmd}"
    return p.returncode, p.stdout.decode("utf-8", "replace")


def tail(text: str, n: int = 25) -> str:
    return "\n".join(text.strip().splitlines()[-n:])


def port_open() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=1):
            return True
    except OSError:
        return False


def api(method: str, path: str, params: Optional[Dict[str, Any]] = None,
        bearer: Optional[str] = None, basic: Optional[Tuple[str, str]] = None,
        timeout: int = 30) -> Any:
    url = URL + path
    data = None
    if params and method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    elif params:
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=method)
    if bearer:
        req.add_header("Authorization", f"Bearer {bearer}")
    elif basic:
        raw = f"{basic[0]}:{basic[1]}".encode()
        req.add_header("Authorization", "Basic " + base64.b64encode(raw).decode())
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", "replace")
    return json.loads(body) if body.strip() else {}


def server_status() -> Optional[str]:
    try:
        return api("GET", "/api/system/status").get("status")
    except (urllib.error.URLError, OSError, ValueError):
        return None


def docker_ok() -> Tuple[bool, str]:
    if not shutil.which("docker"):
        return False, "docker CLI not found (install/start Rancher Desktop or Docker)"
    code, out = run(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=20)
    if code != 0:
        return False, "Docker daemon not reachable — start Rancher Desktop. " + tail(out, 3)
    return True, out.strip()


def load_creds() -> Dict[str, str]:
    env_token = os.environ.get("HARNESS_SONAR_TOKEN")
    if env_token:
        return {"token": env_token}
    try:
        return json.loads(CREDS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_creds(data: Dict[str, str]) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    CREDS.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.chmod(CREDS, 0o600)


def stored_token() -> str:
    t = load_creds().get("token")
    if not t:
        raise CouldNotCheck(f"no SonarQube token in {CREDS} — run: python3 .harness/sonar.py up")
    return t


def strong_password() -> str:
    alphabet = string.ascii_letters + string.digits
    core = "".join(secrets.choice(alphabet) for _ in range(20))
    return core + "aA1!"  # satisfies upper/lower/digit/special rules


# --------------------------------------------------------------------------
# Server lifecycle
# --------------------------------------------------------------------------

def ensure_compose() -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    if not COMPOSE.exists():
        COMPOSE.write_text(COMPOSE_TEMPLATE.format(
            image=IMAGE, container=CONTAINER, port=PORT, compose=COMPOSE), encoding="utf-8")


def wait_up(timeout: int = 420) -> str:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = server_status()
        if last == "UP":
            return last
        if last == "DB_MIGRATION_NEEDED":
            raise CouldNotCheck(f"SonarQube needs a database migration after an image upgrade: "
                                f"open {URL}/setup in a browser, then re-run.")
        code, state = run(["docker", "inspect", "-f", "{{.State.Status}}", CONTAINER], timeout=10)
        if code == 0 and state.strip() in ("exited", "dead"):
            _, logs = run(["docker", "logs", "--tail", "60", CONTAINER], timeout=20)
            hint = ""
            if "max_map_count" in logs:
                hint = ("\nHint: vm.max_map_count is too low in the container VM. "
                        "Raise it (Rancher Desktop: provisioning script, see references/local-services.md).")
            if "OutOfMemory" in logs or "Killed" in logs:
                hint = "\nHint: out of memory — give the Rancher Desktop VM more memory."
            raise CouldNotCheck(f"SonarQube container stopped:\n{tail(logs, 30)}{hint}")
        time.sleep(5)
    raise CouldNotCheck(f"SonarQube did not become UP within {timeout}s (last status {last})")


def bootstrap_credentials() -> None:
    creds = load_creds()
    if creds.get("token"):
        try:
            api("GET", "/api/authentication/validate", bearer=creds["token"])
            check = api("GET", "/api/users/current", bearer=creds["token"])
            if check.get("isLoggedIn"):
                return
        except (urllib.error.URLError, ValueError):
            pass
        print("Stored token is no longer valid; creating a new one.")
    password = creds.get("password")
    if not password:
        password = strong_password()
        try:
            api("POST", "/api/users/change_password",
                {"login": "admin", "previousPassword": "admin", "password": password},
                basic=("admin", "admin"))
        except urllib.error.HTTPError as exc:
            raise CouldNotCheck(
                f"cannot change the default admin password (HTTP {exc.code}). The server was "
                f"set up before and its credentials are not in {CREDS}. Either put a user token "
                "in HARNESS_SONAR_TOKEN, or reset the server data with "
                f"`docker compose -f {COMPOSE} down -v` (deletes all analyses).")
        save_creds({"login": "admin", "password": password})
    name = f"harness-{socket.gethostname().split('.')[0]}-{int(time.time())}"
    try:
        res = api("POST", "/api/user_tokens/generate", {"name": name, "type": "USER_TOKEN"},
                  basic=("admin", password))
    except urllib.error.HTTPError as exc:
        raise CouldNotCheck(f"cannot create a token (HTTP {exc.code}); check {CREDS}")
    save_creds({"login": "admin", "password": password, "token": res["token"], "token_name": name})
    print(f"Created token {name} (stored in {CREDS}, mode 600).")


def cmd_up(_: argparse.Namespace) -> int:
    ok, info = docker_ok()
    if not ok:
        raise CouldNotCheck(info)
    if server_status() == "UP":
        bootstrap_credentials()
        print(f"SonarQube already UP at {URL}")
        return 0
    ensure_compose()
    code, out = run(["docker", "compose", "-f", str(COMPOSE), "up", "-d"], timeout=1200)
    if code != 0:
        hint = ""
        if "i/o timeout" in out or "failed to resolve reference" in out or "TLS handshake" in out:
            hint = ("\nHint: the container VM cannot reach the image registry. Right after a "
                    "Rancher Desktop/VM restart networking can take a minute — retry. If it "
                    "persists, check VPN/proxy settings of the VM.")
        raise CouldNotCheck("docker compose up failed:\n" + tail(out) + hint)
    print(f"Waiting for SonarQube at {URL} (first start takes a few minutes)…")
    wait_up()
    bootstrap_credentials()
    print(f"SonarQube UP at {URL} (login admin; password in {CREDS})")
    return 0


def cmd_down(_: argparse.Namespace) -> int:
    if not COMPOSE.exists():
        print("No shared SonarQube configured.")
        return 0
    code, out = run(["docker", "compose", "-f", str(COMPOSE), "stop"], timeout=300)
    print(tail(out, 5) or "stopped")
    return 0 if code == 0 else 3


def cmd_status(_: argparse.Namespace) -> int:
    ok, info = docker_ok()
    print(f"docker: {'ok ' + info if ok else info}")
    print(f"compose file: {COMPOSE if COMPOSE.exists() else 'missing'}")
    st = server_status()
    print(f"server {URL}: {st or 'not reachable'}")
    creds = load_creds()
    print(f"token: {'present' if creds.get('token') else 'missing'} ({CREDS})")
    if st == "UP" and creds.get("token"):
        try:
            v = urllib.request.urlopen(URL + "/api/server/version", timeout=10).read().decode()
            print(f"version: {v}")
        except OSError:
            pass
        for t in load_project().get("targets", []):
            try:
                res = api("GET", "/api/qualitygates/project_status", {"projectKey": t["key"]},
                          bearer=creds["token"])
                print(f"project {t['key']}: gate {res['projectStatus']['status']}")
            except urllib.error.HTTPError as exc:
                print(f"project {t['key']}: not analysed yet (HTTP {exc.code})")
    return 0 if st == "UP" else 3


# --------------------------------------------------------------------------
# Project analysis
# --------------------------------------------------------------------------

def load_project() -> Dict[str, Any]:
    try:
        return json.loads(PROJECT_CONFIG.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except ValueError as exc:
        raise CouldNotCheck(f"{PROJECT_CONFIG} is not valid JSON: {exc}")


def targets(cfg: Dict[str, Any], wanted: Optional[str]) -> List[Dict[str, Any]]:
    ts = cfg.get("targets") or []
    if wanted:
        ts = [t for t in ts if t["id"] == wanted]
    if not ts:
        raise CouldNotCheck(f"no matching targets in {PROJECT_CONFIG}")
    return ts


def ensure_ready() -> str:
    if server_status() != "UP":
        raise CouldNotCheck(f"SonarQube not running at {URL} — start it: python3 .harness/sonar.py up")
    return stored_token()


def ensure_project(t: Dict[str, Any], tok: str) -> None:
    found = api("GET", "/api/projects/search", {"projects": t["key"]}, bearer=tok)
    if found.get("components"):
        return
    api("POST", "/api/projects/create",
        {"project": t["key"], "name": t.get("name", t["key"]), "mainBranch": "main"}, bearer=tok)


def props_args(props: Dict[str, Any], style: str) -> List[str]:
    out = []
    for k, v in props.items():
        out.append(("/d:" if style == "dotnet" else "-D") + f"{k}={v}")
    return out


def scan_cli(t: Dict[str, Any], tok: str, base: Path) -> Tuple[int, str, Path]:
    workdir_rel = f".harness/state/scannerwork-{t['id']}"
    props = {"sonar.projectKey": t["key"], "sonar.projectName": t.get("name", t["key"]),
             "sonar.working.directory": workdir_rel}
    props.update(t.get("properties", {}))
    scanner = t.get("scanner", "docker")
    if scanner == "docker":
        cmd = ["docker", "run", "--rm", "--network", NETWORK,
               "-e", f"SONAR_HOST_URL={INTERNAL_URL}", "-e", "SONAR_TOKEN",
               "-e", "SONAR_USER_HOME=/tmp/sonar-cache",
               "-v", f"{base}:/usr/src", "-w", "/usr/src", SCANNER_IMAGE] + props_args(props, "cli")
        env = dict(os.environ, SONAR_TOKEN=tok)
    elif scanner == "npx":
        cmd = ["npx", "--yes", "@sonar/scan", f"-Dsonar.host.url={URL}"] + props_args(props, "cli")
        env = dict(os.environ, SONAR_TOKEN=tok)
    else:
        raise CouldNotCheck(f"target {t['id']}: unknown scanner {scanner!r}")
    code, out = run(cmd, cwd=base, timeout=int(t.get("timeout", 1800)), env=env)
    return code, out, base / workdir_rel / "report-task.txt"


REPORT_TASK_CANDIDATES = ["target/sonar/report-task.txt",   # Maven
                          "build/sonar/report-task.txt",    # Gradle
                          ".scannerwork/report-task.txt"]   # sonar-scanner CLI default


def scan_command(t: Dict[str, Any], tok: str, base: Path) -> Tuple[int, str, Path]:
    """Any scanner the ecosystem prefers (Maven, Gradle, a custom CLI call). The command gets
    SONAR_HOST_URL and SONAR_TOKEN in its environment; placeholders: {key} {name} {url}
    {internal_url} {network}. The report-task.txt it writes is found by `report_task` or the
    usual locations (newest one written by this run)."""
    cmd = t["command"].format(key=t["key"], name=t.get("name", t["key"]), url=URL,
                              internal_url=INTERNAL_URL, network=NETWORK)
    started = time.time()
    env = dict(os.environ, SONAR_HOST_URL=URL, SONAR_TOKEN=tok)
    code, out = run_shell(cmd, base, int(t.get("timeout", 1800)), env=env)
    cands = [base / t["report_task"]] if t.get("report_task") else [base / c for c in REPORT_TASK_CANDIDATES]
    fresh = sorted((c for c in cands if c.exists() and c.stat().st_mtime >= started - 2),
                   key=lambda c: -c.stat().st_mtime)
    return code, out.replace(tok, "<token>"), (fresh[0] if fresh else cands[0])


def scan_dotnet(t: Dict[str, Any], tok: str, base: Path) -> Tuple[int, str, Path]:
    if not shutil.which("dotnet"):
        raise CouldNotCheck("dotnet SDK not found")
    _, global_tools = run(["dotnet", "tool", "list", "--global"], timeout=60)
    _, local_tools = run(["dotnet", "tool", "list"], cwd=base, timeout=60)
    if "dotnet-sonarscanner" not in (global_tools + local_tools).lower():
        raise CouldNotCheck("dotnet-sonarscanner is not installed "
                            "(dotnet tool install --global dotnet-sonarscanner)")
    begin = ["dotnet", "sonarscanner", "begin", f"/k:{t['key']}", f"/n:{t.get('name', t['key'])}",
             f"/d:sonar.host.url={URL}", f"/d:sonar.token={tok}"] + props_args(t.get("properties", {}), "dotnet")
    log = []
    code, out = run(begin, cwd=base, timeout=600)
    log.append(out)
    if code != 0:
        return code, "\n".join(log), Path()
    for step in ("build", "test"):
        if t.get(step):
            code, out = run_shell(t[step], base, int(t.get("timeout", 1800)))
            log.append(f"$ {t[step]}\n{out}")
            if code != 0:
                run(["dotnet", "sonarscanner", "end", f"/d:sonar.token={tok}"], cwd=base, timeout=600)
                return code, "\n".join(log) + f"\n[harness] {step} step failed; analysis aborted", Path()
    code, out = run(["dotnet", "sonarscanner", "end", f"/d:sonar.token={tok}"], cwd=base, timeout=1800)
    log.append(out)
    return code, "\n".join(log), base / ".sonarqube" / "out" / ".sonar" / "report-task.txt"


CE_TASK_RE = re.compile(r"api/ce/task\?id=([\w-]+)")


def wait_task(report_task: Path, tok: str, timeout: int = 900, scanner_output: str = "") -> str:
    """Server-side task id from report-task.txt, or — when a scanner (Maven, Gradle, a container)
    wrote it elsewhere — from the `api/ce/task?id=…` line every scanner prints."""
    task_id = None
    try:
        lines = report_task.read_text(encoding="utf-8").splitlines()
        task_id = dict(ln.split("=", 1) for ln in lines if "=" in ln).get("ceTaskId")
    except OSError:
        pass
    if not task_id:
        found = CE_TASK_RE.findall(scanner_output)
        task_id = found[-1] if found else None
    if not task_id:
        raise CouldNotCheck(f"no analysis task id: {report_task} missing and the scanner output "
                            "has no api/ce/task?id= line")
    deadline = time.time() + timeout
    while time.time() < deadline:
        task = api("GET", "/api/ce/task", {"id": task_id}, bearer=tok)["task"]
        if task["status"] == "SUCCESS":
            return task_id
        if task["status"] in ("FAILED", "CANCELED"):
            raise CouldNotCheck(f"server-side analysis {task['status']}: {task.get('errorMessage', '')}")
        time.sleep(3)
    raise CouldNotCheck("server-side analysis did not finish in time")


def changed_files() -> Optional[List[str]]:
    def git(args: List[str]) -> Optional[str]:
        code, out = run(["git", *args], cwd=ROOT, timeout=60)
        return out if code == 0 else None
    if git(["rev-parse", "--is-inside-work-tree"]) is None:
        return None
    files = set()
    for args in (["diff", "--name-only", "--relative", "HEAD"],
                 ["ls-files", "--others", "--exclude-standard"]):
        out = git(args)
        if out:
            files.update(f.strip() for f in out.splitlines() if f.strip())
    return sorted(files)


def changed_lines(files: List[str]) -> Dict[str, Optional[set]]:
    """Added/modified line numbers per changed file; None = whole file is new (untracked)."""
    result: Dict[str, Optional[set]] = {}
    code, untracked = run(["git", "ls-files", "--others", "--exclude-standard"], cwd=ROOT, timeout=60)
    for f in (untracked.splitlines() if code == 0 else []):
        if f.strip():
            result[f.strip()] = None
    code, diff = run(["git", "diff", "--relative", "-U0", "--no-color", "--no-ext-diff", "HEAD"], cwd=ROOT, timeout=60)
    current = None
    for raw in (diff.splitlines() if code == 0 else []):
        if raw.startswith("+++ "):
            target = raw[4:].strip().strip('"')
            current = None if target == "/dev/null" else (target[2:] if target.startswith("b/") else target)
            if current is not None:
                result.setdefault(current, set())
        elif raw.startswith("@@") and current is not None:
            head = raw.split("+", 1)[1].split(" ", 1)[0]
            start, _, count = head.partition(",")
            n = int(count) if count else 1
            lines = result.get(current)
            if lines is not None:
                lines.update(range(int(start), int(start) + n))
    return result


def issue_severity(issue: Dict[str, Any]) -> str:
    if issue.get("severity"):
        return issue["severity"]
    impacts = issue.get("impacts") or []
    best = "INFO"
    for imp in impacts:
        sev = IMPACT_TO_SEVERITY.get(imp.get("severity", ""), "INFO")
        if SEVERITY_ORDER.index(sev) < SEVERITY_ORDER.index(best):
            best = sev
    return best


def fetch_issues(key: str, tok: str) -> Tuple[List[Dict[str, Any]], int]:
    issues: List[Dict[str, Any]] = []
    page, total = 1, 0
    while True:
        res = api("GET", "/api/issues/search",
                  {"components": key, "resolved": "false", "ps": 500, "p": page}, bearer=tok)
        total = int(res.get("paging", {}).get("total", res.get("total", 0)))
        issues.extend(res.get("issues", []))
        if page * 500 >= min(total, 10000) or not res.get("issues"):
            break
        page += 1
    return issues, total


# --------------------------------------------------------------------------
# Code metrics: quality profile, per-item baseline, measures
# --------------------------------------------------------------------------

# Logical metrics, independent of language. Each lists candidate rule keys: the shared RSPEC
# key first, then language-specific legacy keys (Python's cyclomatic rule is "FunctionComplexity").
# The first candidate a language has is used; its threshold parameter is chosen by name, because
# parameter order differs between languages and API calls (Java S107 also has "constructorMax",
# VB.NET S3776 "propertyThreshold", S110 "filteredClasses"). Override limits per project with
# "metrics_profile": {"limits": {...}}; add or tune any other rule with "metrics_profile.rules".
METRICS: Dict[str, Dict[str, Any]] = {
    "cognitive_complexity":  {"rules": ["S3776"], "limit": 15},
    "cyclomatic_complexity": {"rules": ["S1541", "FunctionComplexity"], "limit": 10},
    "class_complexity":      {"rules": ["S1311", "ClassComplexity"], "limit": 200},
    "function_lines":        {"rules": ["S138"], "limit": 80},
    "file_lines":            {"rules": ["S104"], "limit": 600},
    "parameters":            {"rules": ["S107"], "limit": 7},   # 5 is noisy for DI-injected handlers
    "nesting":               {"rules": ["S134"], "limit": 4},
    "expression_operators":  {"rules": ["S1067"], "limit": 4},
    "nested_functions":      {"rules": ["S2004"], "limit": 4},
    "class_coupling":        {"rules": ["S1200"], "limit": 30},
    "inheritance_depth":     {"rules": ["S110"], "limit": 5},
    "nested_ternaries":      {"rules": ["S3358"], "limit": True},
}
EXCLUDED_PARAM_RE = re.compile(r"constructor|property|filter|exclude|ignore|minimal|count|regex|pattern|format", re.I)

METRIC_GUIDANCE = {
    "S3776": "Lower cognitive complexity: guard clauses / early returns instead of nesting, extract "
             "well-named helpers for each branch, replace flag arguments and long if/switch chains "
             "with a lookup table or separate functions.",
    "S1541": "Too many paths through one function: split it by responsibility and move decisions "
             "into small helpers or a lookup table.",
    "S1311": "The class does too much: split it by responsibility.",
    "S138": "Split the function into smaller well-named steps.",
    "S107": "Group related parameters into an object/record, or split the function.",
    "S134": "Flatten: invert conditions and return early, or extract the inner block into a function.",
    "S104": "Split the file by responsibility (separate components/modules), not by arbitrary cut.",
    "S1067": "Name the sub-conditions (local variables or small predicate functions).",
    "S2004": "Move inner functions out to module level or into a separate helper.",
    "S1200": "This class depends on too many types: split responsibilities or depend on an interface/facade.",
    "S110": "Prefer composition over deeper inheritance.",
    "S3358": "Replace nested ternaries with if/else or a small function.",
    "duplication": "Extract the shared code into one function/component/module and call it from both "
                   "places. If the duplication is intentional, say why in your answer.",
}
METRIC_GUIDANCE["FunctionComplexity"] = METRIC_GUIDANCE["S1541"]
METRIC_GUIDANCE["ClassComplexity"] = METRIC_GUIDANCE["S1311"]

MEASURE_KEYS = ("ncloc,files,functions,classes,complexity,cognitive_complexity,"
                "duplicated_lines_density,duplicated_lines,duplicated_blocks,"
                "sqale_rating,sqale_debt_ratio,code_smells,coverage")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")
RATING = {"1.0": "A", "2.0": "B", "3.0": "C", "4.0": "D", "5.0": "E"}
_REPOS: Dict[str, List[str]] = {}


def rule_short(rule: str) -> str:
    return rule.split(":", 1)[-1]


def target_prefix(t: Dict[str, Any]) -> str:
    base_rel = os.path.relpath(str((ROOT / t.get("base", ".")).resolve()), str(ROOT))
    return "" if base_rel == "." else base_rel.rstrip("/") + "/"


def profile_cfg(cfg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    mp = cfg.get("metrics_profile", {})
    if mp is False:
        return None
    mp = dict(mp or {})
    mp.setdefault("name", "Harness way")
    mp.setdefault("parent", "Sonar agentic AI")  # used where the language has it (TS/JS on 26.11)
    limits = {name: spec["limit"] for name, spec in METRICS.items()}
    unknown = set(mp.get("limits") or {}) - set(METRICS)
    if unknown:
        raise CouldNotCheck(f"metrics_profile.limits: unknown metric(s) {sorted(unknown)}; "
                            f"known: {', '.join(METRICS)}")
    limits.update(mp.get("limits") or {})
    mp["limits"] = limits
    mp["rules"] = dict(mp.get("rules") or {})
    return mp


def metric_rule_keys(cfg: Dict[str, Any]) -> set:
    """Rule keys (without repository) whose findings are gated as metrics (per-item baseline)."""
    mp = profile_cfg(cfg)
    if not mp:
        return set()
    keys = {k for name, v in mp["limits"].items() if v not in (False, None) for k in METRICS[name]["rules"]}
    keys |= {rule_short(k) for k, v in mp["rules"].items() if v not in (False, None)}
    return keys


def target_languages(t: Dict[str, Any], tok: str) -> List[str]:
    if t.get("languages"):
        return list(t["languages"])
    if t.get("kind") == "dotnet":
        return ["cs"]
    try:
        res = api("GET", "/api/measures/component",
                  {"component": t["key"], "metricKeys": "ncloc_language_distribution"}, bearer=tok)
    except urllib.error.HTTPError:
        return []
    for m in res.get("component", {}).get("measures", []):
        return [p.split("=", 1)[0] for p in m.get("value", "").split(";") if "=" in p]
    return []


def language_repos(lang: str, tok: str) -> List[str]:
    if lang not in _REPOS:
        repos = api("GET", "/api/rules/repositories", {"language": lang}, bearer=tok).get("repositories", [])
        _REPOS[lang] = [r["key"] for r in repos if not r["key"].startswith(("external_", "roslyn", "common-"))]
    return _REPOS[lang]


def find_rule(lang: str, key: str, tok: str) -> Optional[Dict[str, Any]]:
    """`key` is "S3776" (any repository of the language) or "repo:S3776" (only if it is the language's)."""
    repos = language_repos(lang, tok)
    if ":" in key:
        repo, short = key.split(":", 1)
        if repo not in repos:
            return None
        repos = [repo]
    else:
        short = key
    for repo in repos:
        try:
            return api("GET", "/api/rules/show", {"key": f"{repo}:{short}"}, bearer=tok)["rule"]
        except urllib.error.HTTPError:
            continue
    return None


def threshold_param(rule: Dict[str, Any]) -> Optional[str]:
    params = [p for p in rule.get("params") or []
              if p.get("type", "INTEGER") in ("INTEGER", "FLOAT") and not EXCLUDED_PARAM_RE.search(p["key"])]
    for p in params:
        if p["key"].lower() in ("max", "maximum", "threshold"):
            return p["key"]
    for p in params:
        if re.search(r"max|threshold", p["key"], re.I):
            return p["key"]
    return params[0]["key"] if len(params) == 1 else None


def resolve_metric_rules(lang: str, tok: str, mp: Dict[str, Any]) -> Tuple[List[Tuple[Dict[str, Any], Dict[str, Any], str]], List[str]]:
    """[(rule, params, label)] to activate for one language, plus notes on what was skipped."""
    out: List[Tuple[Dict[str, Any], Dict[str, Any], str]] = []
    notes: List[str] = []

    def params_for(rule: Dict[str, Any], value: Any, label: str) -> Optional[Dict[str, Any]]:
        if value is True:
            return {}
        if isinstance(value, dict):
            return value
        pk = threshold_param(rule)
        if not pk:
            notes.append(f"{label}: {rule['key']} has no clear threshold parameter "
                         f"({', '.join(p['key'] for p in rule.get('params') or [])}) — set it explicitly")
            return None
        return {pk: value}

    for name, value in mp["limits"].items():
        if value in (False, None):
            continue
        rule = next((r for r in (find_rule(lang, k, tok) for k in METRICS[name]["rules"]) if r), None)
        if not rule:
            continue
        params = params_for(rule, value, name)
        if params is not None:
            out.append((rule, params, name))
    for key, value in mp["rules"].items():
        if value in (False, None):
            continue
        rule = find_rule(lang, key, tok)
        if rule:
            params = params_for(rule, value, key)
            if params is not None:
                out = [o for o in out if o[0]["key"] != rule["key"]] + [(rule, params, key)]
    return out, notes


def ensure_profile(t: Dict[str, Any], tok: str, cfg: Dict[str, Any]) -> List[str]:
    """Child of the parent profile with the metric rules on; assigned to this project only."""
    mp = profile_cfg(cfg)
    if not mp:
        return ["metrics_profile is false: project keeps its current quality profile"]
    langs = target_languages(t, tok)
    if not langs:
        return [f"{t['id']}: languages unknown — scan once or set \"languages\" in sonar.json"]
    notes = []
    for lang in langs:
        rules, skipped = resolve_metric_rules(lang, tok, mp)
        if not rules:
            continue
        profiles = api("GET", "/api/qualityprofiles/search", {"language": lang}, bearer=tok).get("profiles", [])
        mine = next((p for p in profiles if p["name"] == mp["name"]), None)
        # Parent: the configured one if this language has it (e.g. "Sonar agentic AI" exists only
        # for some languages), else the language's default profile (what the project used before).
        parent = (next((p for p in profiles if p["name"] == mp.get("parent")), None)
                  or next((p for p in profiles if p.get("isDefault") and p["name"] != mp["name"]), None)
                  or next((p for p in profiles if p.get("isBuiltIn")), None))
        if mine is None:
            mine = api("POST", "/api/qualityprofiles/create",
                       {"language": lang, "name": mp["name"]}, bearer=tok)["profile"]
        if parent and parent["key"] != mine["key"] and mine.get("parentKey") != parent["key"]:
            api("POST", "/api/qualityprofiles/change_parent",
                {"language": lang, "qualityProfile": mp["name"],
                 "parentQualityProfile": parent["name"]}, bearer=tok)
        done = []
        for rule, params, label in rules:
            body = {"key": mine["key"], "rule": rule["key"]}
            if params:
                body["params"] = ";".join(f"{k}={v}" for k, v in params.items())
            api("POST", "/api/qualityprofiles/activate_rule", body, bearer=tok)
            done.append(f"{label}→{rule_short(rule['key'])}"
                        + "".join(f".{k}={v}" for k, v in params.items()))
        api("POST", "/api/qualityprofiles/add_project",
            {"language": lang, "project": t["key"], "qualityProfile": mp["name"]}, bearer=tok)
        notes.append(f"{t['id']} [{lang}] profile '{mp['name']}' (inherits "
                     f"{parent['name'] if parent else 'nothing'}): {' '.join(done)}")
        notes.extend(f"{t['id']} [{lang}] skipped {s}" for s in skipped)
    return notes or [f"{t['id']}: no metric rules exist for languages {', '.join(langs)}"]


def issue_name(issue: Dict[str, Any], path: str) -> str:
    """Stable-ish identity of the function/class an issue is about: its highlighted name,
    or the whole declaration line when the highlight is not an identifier (e.g. `=>`)."""
    tr = issue.get("textRange") or {}
    start = tr.get("startLine") or issue.get("line")
    if not start:
        return ""
    try:
        line = (ROOT / path).read_text(encoding="utf-8", errors="replace").splitlines()[start - 1]
    except (OSError, IndexError):
        return ""
    token = line[tr.get("startOffset", 0):tr.get("endOffset")] if tr.get("endLine") == start else ""
    text = token if re.search(r"\w", token or "") else line
    return " ".join(text.split())[:100]


def issue_value(issue: Dict[str, Any]) -> float:
    m = NUM_RE.search(issue.get("message", ""))
    return float(m.group(0)) if m else 0.0


def touches(issue: Dict[str, Any], lines: Optional[set], margin: int) -> bool:
    """Primary or secondary locations (e.g. each complexity increment) on changed lines."""
    if lines is None:
        return True
    starts = [issue.get("line")]
    for flow in issue.get("flows") or []:
        for loc in flow.get("locations") or []:
            starts.append((loc.get("textRange") or {}).get("startLine"))
    return any(s is not None and any(abs(s - c) <= margin for c in lines) for s in starts)


def load_item_baseline(t: Dict[str, Any]) -> Optional[Dict[str, Dict[str, List[float]]]]:
    try:
        data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    entry = data.get(f"sonar-items:{t['id']}")
    return entry.get("items") if isinstance(entry, dict) else None


def classify(cur: Dict[str, List[float]], base: Dict[str, List[float]]) -> List[Tuple[str, float, Optional[float]]]:
    """Compare one file+rule: {name: [values]} now vs baseline. Returns regressions as
    (name, value, previous value or None when new). Higher values are worse. Items whose
    name changed (signature edited, moved) are matched by value before counting as new."""
    regs: List[Tuple[str, float, Optional[float]]] = []
    left_cur: List[Tuple[str, float]] = []
    left_base: List[float] = []
    for name, values in cur.items():
        c = sorted(values, reverse=True)
        b = sorted(base.get(name, []), reverse=True)
        for i, v in enumerate(c):
            if i < len(b):
                if v > b[i]:
                    regs.append((name, v, b[i]))
            else:
                left_cur.append((name, v))
        left_base.extend(b[len(c):])
    for name, values in base.items():
        if name not in cur:
            left_base.extend(values)
    left_base.sort()
    for name, v in sorted(left_cur, key=lambda x: -x[1]):
        fit = next((i for i, b in enumerate(left_base) if b >= v), None)
        if fit is None:
            regs.append((name, v, None))
        else:
            left_base.pop(fit)
    return regs


def component_tree(t: Dict[str, Any], tok: str, metric_keys: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    page = 1
    while True:
        res = api("GET", "/api/measures/component_tree",
                  {"component": t["key"], "metricKeys": metric_keys, "qualifiers": "FIL",
                   "ps": 500, "p": page}, bearer=tok)
        comps = res.get("components", [])
        out.extend(comps)
        if page * 500 >= int(res.get("paging", {}).get("total", 0)) or not comps:
            return out
        page += 1


def measures_of(comp: Dict[str, Any]) -> Dict[str, str]:
    return {m["metric"]: m.get("value", "") for m in comp.get("measures", [])}


def file_measures(t: Dict[str, Any], tok: str, repo_file: str, keys: str) -> Optional[Dict[str, str]]:
    prefix = target_prefix(t)
    if prefix and not repo_file.startswith(prefix):
        return None
    try:
        res = api("GET", "/api/measures/component",
                  {"component": f"{t['key']}:{repo_file[len(prefix):]}", "metricKeys": keys}, bearer=tok)
    except urllib.error.HTTPError:
        return None
    return measures_of(res.get("component", {}))


def duplication_blocks(t: Dict[str, Any], tok: str, repo_file: str,
                       lines: Optional[set]) -> List[str]:
    prefix = target_prefix(t)
    try:
        res = api("GET", "/api/duplications/show",
                  {"key": f"{t['key']}:{repo_file[len(prefix):]}"}, bearer=tok)
    except urllib.error.HTTPError:
        return []
    files = res.get("files", {})
    out = []
    for dup in res.get("duplications", []):
        blocks = dup.get("blocks", [])
        mine = [b for b in blocks if files.get(b.get("_ref"), {}).get("key", "").endswith(":" + repo_file[len(prefix):])]
        others = [b for b in blocks if b not in mine]
        for b in mine:
            rng = set(range(b["from"], b["from"] + b["size"]))
            if lines is not None and not (rng & lines):
                continue
            where = ", ".join(f"{prefix}{files.get(o.get('_ref'), {}).get('name', '?')}:{o['from']}-{o['from'] + o['size'] - 1}"
                              for o in others) or "elsewhere in the same file"
            out.append(f"{repo_file}:{b['from']}-{b['from'] + b['size'] - 1} duplicates {where}")
    return out


def collect_items(t: Dict[str, Any], tok: str, cfg: Dict[str, Any],
                  issues: List[Dict[str, Any]]) -> Dict[str, Dict[str, List[float]]]:
    prefix = target_prefix(t)
    keys = metric_rule_keys(cfg)
    items: Dict[str, Dict[str, List[float]]] = {}
    for i in issues:
        short = rule_short(i.get("rule", ""))
        if short not in keys:
            continue
        comp = i.get("component", "")
        path = prefix + (comp.split(":", 1)[1] if ":" in comp else comp)
        items.setdefault(f"{path}|{short}", {}).setdefault(issue_name(i, path), []).append(issue_value(i))
    for comp in component_tree(t, tok, "duplicated_lines"):
        value = float(measures_of(comp).get("duplicated_lines") or 0)
        if value > 0:
            items[f"{prefix}{comp['path']}|duplication"] = {"": [value]}
    return items


def ranges(nums: List[int]) -> str:
    out: List[str] = []
    for n in sorted(nums):
        if out and "-" not in out[-1].split(",")[-1] and int(out[-1]) == n - 1:
            out[-1] = f"{out[-1]}-{n}"
        elif out and "-" in out[-1] and int(out[-1].split("-")[1]) == n - 1:
            out[-1] = f"{out[-1].split('-')[0]}-{n}"
        else:
            out.append(str(n))
    return ", ".join(out)


def changed_lines_coverage(t: Dict[str, Any], tok: str, line_map: Dict[str, Optional[set]],
                           cfg: Dict[str, Any]) -> Optional[Tuple[int, int, List[Tuple[str, List[int]]]]]:
    """(covered, executable, [(file, uncovered changed lines)]) from the coverage Sonar imported;
    None when no touched file has line coverage (no report imported for that language)."""
    if cfg.get("changed_lines_coverage", {}).get("enabled") is False:
        return None
    prefix = target_prefix(t)
    covered = executable = 0
    gaps: List[Tuple[str, List[int]]] = []
    for path in sorted(line_map):
        if prefix and not path.startswith(prefix):
            continue
        try:
            src = api("GET", "/api/sources/lines", {"key": f"{t['key']}:{path[len(prefix):]}"},
                      bearer=tok).get("sources", [])
        except urllib.error.HTTPError:
            continue
        lines = line_map[path]
        hit = [s for s in src if "lineHits" in s and (lines is None or s["line"] in lines)]
        if not hit:
            continue
        miss = [s["line"] for s in hit if not s["lineHits"]]
        executable += len(hit)
        covered += len(hit) - len(miss)
        if miss:
            gaps.append((path, miss))
    return (covered, executable, gaps) if executable else None


def fmt_num(v: Any) -> str:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return "-"
    return f"{f:g}"


def report_target(t: Dict[str, Any], tok: str, only_changed: bool, cfg: Dict[str, Any]) -> int:
    key = t["key"]
    gate = api("GET", "/api/qualitygates/project_status", {"projectKey": key},
               bearer=tok)["projectStatus"]["status"]
    issues, total = fetch_issues(key, tok)
    prefix = target_prefix(t)
    metric_keys = metric_rule_keys(cfg)

    def repo_path(issue: Dict[str, Any]) -> str:
        comp = issue.get("component", "")
        rel = comp.split(":", 1)[1] if ":" in comp else comp
        return prefix + rel

    def is_metric(issue: Dict[str, Any]) -> bool:
        return rule_short(issue.get("rule", "")) in metric_keys

    def order(i: Dict[str, Any]) -> Tuple[int, str, int]:
        return SEVERITY_ORDER.index(issue_severity(i)), repo_path(i), i.get("line", 0)

    labels: Dict[str, str] = {}
    uncovered_changed = False

    def show(items: List[Dict[str, Any]], limit: int) -> None:
        for i in items[:limit]:
            loc = f"{repo_path(i)}:{i.get('line', '-')}"
            extra = labels.get(i.get("key", ""), "")
            print(f"  {loc} [{issue_severity(i)}] {i.get('rule')} {i.get('message', '').strip()}{extra}")
        if len(items) > limit:
            print(f"  … {len(items) - limit} more — {URL}/project/issues?id={urllib.parse.quote(key)}&resolved=false")

    fail_sev = set(cfg.get("fail_on_severities", ["BLOCKER", "CRITICAL", "MAJOR"]))
    limit = int(cfg.get("max_issues_shown", 25))
    margin = int(cfg.get("line_margin", 1))
    shown = sorted(issues, key=order)
    new: List[Dict[str, Any]] = []
    older: List[Dict[str, Any]] = []
    blocking: List[Dict[str, Any]] = []
    dup_regressions: List[str] = []
    metric_regs = 0
    changed = changed_files() if only_changed else None
    if only_changed and changed is not None:
        line_map = changed_lines(changed)
        base_items = load_item_baseline(t) if metric_keys else None
        in_changed = [i for i in shown if repo_path(i) in line_map]
        groups: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
        for i in in_changed:
            path = repo_path(i)
            if is_metric(i) and base_items is not None:
                groups.setdefault(f"{path}|{rule_short(i['rule'])}", {}).setdefault(
                    issue_name(i, path), []).append(i)
                continue
            on_change = touches(i, line_map[path], margin) if is_metric(i) else (
                line_map[path] is None or i.get("line") is None
                or any(abs(i["line"] - c) <= margin for c in line_map[path]))
            (new if on_change else older).append(i)
        # Metric issues: new over the limit, or worse than the baseline value → blocking.
        for gkey, by_name in groups.items():
            cur = {n: [issue_value(i) for i in lst] for n, lst in by_name.items()}
            regs = classify(cur, base_items.get(gkey, {}) if base_items else {})
            flagged = set()
            for name, value, was in regs:
                cand = next(i for i in by_name[name]
                            if issue_value(i) == value and i.get("key") not in flagged)
                flagged.add(cand.get("key"))
                labels[cand.get("key", "")] = " (new over the limit)" if was is None else f" (was {was:g})"
                new.append(cand)
            older.extend(i for lst in by_name.values() for i in lst if i.get("key") not in flagged)
            metric_regs += len(regs)
        # Duplication: more duplicated lines in a touched file than recorded.
        if base_items is not None and "duplication" not in cfg.get("metrics_skip", []):
            for path in sorted(line_map):
                m = file_measures(t, tok, path, "duplicated_lines")
                if not m:
                    continue
                now = float(m.get("duplicated_lines") or 0)
                was = (base_items.get(f"{path}|duplication", {}).get("") or [0.0])[0]
                if now > was:
                    blocks = duplication_blocks(t, tok, path, line_map[path]) or duplication_blocks(t, tok, path, None)
                    dup_regressions.append(f"  {path}: duplicated lines {was:g} → {now:g}")
                    dup_regressions.extend(f"    {b}" for b in blocks[:5])
        blocking = [i for i in new if issue_severity(i) in fail_sev or is_metric(i)]
        print(f"SonarQube {key} — quality gate {gate} — {total} open issue(s) in project; "
              f"new on your changes: {len(new)}; pre-existing in files you touched: {len(older)}")
        show(new, limit)
        if dup_regressions:
            print("  new duplication in files you touched:")
            print("\n".join(dup_regressions))
        rules_hit = sorted({rule_short(i["rule"]) for i in new if is_metric(i)})
        if dup_regressions:
            rules_hit.append("duplication")
        for r in rules_hit:
            if r in METRIC_GUIDANCE:
                print(f"  → {r}: {METRIC_GUIDANCE[r]}")
        if older:
            print(f"  pre-existing in touched files (not blocking, fix only if in scope): {len(older)}")
            show(older, 5)
        if metric_keys and base_items is None:
            print("  note: no metric baseline for this target — metric issues are judged by changed "
                  "lines only (record one on a clean tree: python3 .harness/sonar.py baseline)")
        touched = [p for p in sorted(line_map)
                   if (not prefix or p.startswith(prefix)) and not p.startswith(".harness/")]
        rows = []
        for p in touched:
            if len(rows) >= 8:
                break
            m = file_measures(t, tok, p, "cognitive_complexity,complexity,ncloc,duplicated_lines_density,coverage")
            if m:
                rows.append(f"  {p}: cognitive {fmt_num(m.get('cognitive_complexity'))}, cyclomatic "
                            f"{fmt_num(m.get('complexity'))}, {fmt_num(m.get('ncloc'))} lines, "
                            f"duplicated {fmt_num(m.get('duplicated_lines_density'))}%"
                            + (f", coverage {fmt_num(m.get('coverage'))}%" if m.get("coverage") else ""))
        if rows:
            print("  metrics of files you touched:")
            print("\n".join(rows))
        cov = changed_lines_coverage(t, tok, line_map, cfg)
        if cov:
            covered, executable, gaps = cov
            pct = 100.0 * covered / executable
            print(f"  test coverage of the lines you changed: {covered}/{executable} executable lines "
                  f"covered ({pct:.0f}%)")
            for path, uncovered in gaps[:10]:
                print(f"    {path}: not executed by any test: lines {ranges(uncovered)}")
            cc = cfg.get("changed_lines_coverage", {})
            if gaps and pct < float(cc.get("min", 80)):
                uncovered_changed = True
                print("  → Add or extend a test that executes these lines and asserts their result "
                      "(executing is not enough — assert the behaviour). If a line cannot be tested "
                      "sensibly, say why in your answer.")
    else:
        print(f"SonarQube {key} — quality gate {gate} — {total} open issue(s) in project")
        show(shown, limit)
    if not only_changed and issues:
        by_rule: Dict[str, int] = {}
        for i in issues:
            by_rule[i.get("rule", "?")] = by_rule.get(i.get("rule", "?"), 0) + 1
        top = sorted(by_rule.items(), key=lambda kv: -kv[1])[:8]
        print("  most frequent rules: " + ", ".join(f"{r} ({n})" for r, n in top))
    if blocking or dup_regressions:
        print(f"  → Blocking: {len(blocking)} issue(s) (metric regressions, or "
              f"{'/'.join(sorted(fail_sev))} on lines you changed)"
              + (f" and new duplication in {sum(1 for d in dup_regressions if not d.startswith('    '))} file(s)"
                 if dup_regressions else "")
              + ". Fix them, or explain in your answer why a finding is a false positive "
                "(do not add NOSONAR without a reason).")
    gate_fail = gate == "ERROR" and cfg.get("fail_on_quality_gate", False)
    print(f"sonar-metrics target={t['id']} total_open={total} new_issues={len(new) if only_changed else -1} "
          f"metric_regressions={metric_regs} new_duplication_files="
          f"{sum(1 for d in dup_regressions if not d.startswith('    '))} "
          f"blocking={len(blocking)} gate={gate}")
    if blocking or dup_regressions or gate_fail:
        return 1
    if uncovered_changed:
        return 1 if cfg.get("changed_lines_coverage", {}).get("block") else 2
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    cfg = load_project()
    tok = ensure_ready()
    worst = 0
    for t in targets(cfg, args.target):
        base = (ROOT / t.get("base", ".")).resolve()
        ensure_project(t, tok)
        for pre in t.get("pre", []):
            code, out = run_shell(pre, ROOT, int(t.get("timeout", 1800)))
            if code != 0:
                raise CouldNotCheck(f"pre-step failed for {t['id']}: {pre}\n{tail(out)}")
        kind = t.get("kind", "cli")
        if kind == "dotnet":
            code, out, report_task = scan_dotnet(t, tok, base)
        elif kind == "cli":
            code, out, report_task = scan_cli(t, tok, base)
        elif kind == "command":
            code, out, report_task = scan_command(t, tok, base)
        else:
            raise CouldNotCheck(f"target {t['id']}: unknown kind {kind!r}")
        if code != 0:
            raise CouldNotCheck(f"scanner failed for {t['id']} (exit {code}):\n{tail(out, 30)}")
        wait_task(report_task, tok, scanner_output=out)
        worst = max(worst, report_target(t, tok, args.changed, cfg))
    return worst


def cmd_issues(args: argparse.Namespace) -> int:
    cfg = load_project()
    tok = ensure_ready()
    worst = 0
    for t in targets(cfg, args.target):
        worst = max(worst, report_target(t, tok, args.changed, cfg))
    return worst


def cmd_profile(args: argparse.Namespace) -> int:
    cfg = load_project()
    tok = ensure_ready()
    for t in targets(cfg, args.target):
        ensure_project(t, tok)
        for note in ensure_profile(t, tok, cfg):
            print(note)
    print("The profile applies from the next analysis: run `python3 .harness/sonar.py scan`, "
          "then `python3 .harness/sonar.py baseline` on a clean tree.")
    return 0


def cmd_baseline(args: argparse.Namespace) -> int:
    cfg = load_project()
    tok = ensure_ready()
    dirty = [f for f in (changed_files() or []) if not f.startswith(".harness/")]
    try:
        data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    code, head = run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, timeout=30)
    for t in targets(cfg, args.target):
        try:
            analyses = api("GET", "/api/project_analyses/search", {"project": t["key"], "ps": 1}, bearer=tok)
        except urllib.error.HTTPError:
            analyses = {}
        last = (analyses.get("analyses") or [{}])[0].get("date")
        if not last:
            raise CouldNotCheck(f"{t['key']} has no analysis yet — run: python3 .harness/sonar.py scan")
        issues, _ = fetch_issues(t["key"], tok)
        items = collect_items(t, tok, cfg, issues)
        data[f"sonar-items:{t['id']}"] = {"items": items, "analysis": last, "recorded": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                          "commit": head.strip() if code == 0 else None}
        n_metric = sum(len(v) for k, by in items.items() if not k.endswith("|duplication") for v in by.values())
        n_dup = sum(1 for k in items if k.endswith("|duplication"))
        print(f"✓ {t['id']}: {n_metric} metric item(s) over the limit, {n_dup} file(s) with duplication "
              f"(analysis {last})")
    BASELINE_PATH.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if dirty:
        print(f"note: the working tree has {len(dirty)} uncommitted change(s); the baseline reflects the "
              "last analysis, which may include them.")
    return 0


def cmd_measures(args: argparse.Namespace) -> int:
    cfg = load_project()
    tok = ensure_ready()
    for t in targets(cfg, args.target):
        try:
            res = api("GET", "/api/measures/component", {"component": t["key"], "metricKeys": MEASURE_KEYS},
                      bearer=tok)
        except urllib.error.HTTPError as exc:
            raise CouldNotCheck(f"{t['key']}: no measures (HTTP {exc.code}) — run a scan first")
        m = measures_of(res.get("component", {}))
        funcs = float(m.get("functions") or 0)
        per_fn = f" ({float(m.get('complexity') or 0) / funcs:.1f} per function)" if funcs else ""
        print(f"SonarQube metrics — {t['key']}")
        print(f"  size: {fmt_num(m.get('ncloc'))} lines of code, {fmt_num(m.get('files'))} files, "
              f"{fmt_num(m.get('functions'))} functions, {fmt_num(m.get('classes'))} classes")
        print(f"  complexity: cyclomatic {fmt_num(m.get('complexity'))}{per_fn}, "
              f"cognitive {fmt_num(m.get('cognitive_complexity'))}")
        print(f"  duplication: {fmt_num(m.get('duplicated_lines_density'))}% "
              f"({fmt_num(m.get('duplicated_blocks'))} blocks, {fmt_num(m.get('duplicated_lines'))} lines)")
        print(f"  maintainability: rating {RATING.get(m.get('sqale_rating', ''), '-')}, debt ratio "
              f"{fmt_num(m.get('sqale_debt_ratio'))}%, {fmt_num(m.get('code_smells'))} code smells; "
              f"coverage {fmt_num(m.get('coverage'))}%")
        comps = component_tree(t, tok, "cognitive_complexity,complexity,ncloc,duplicated_lines_density")
        prefix = target_prefix(t)
        if args.changed:
            touched = set(changed_files() or [])
            comps = [c for c in comps if prefix + c["path"] in touched]
        def top(metric: str) -> List[Dict[str, Any]]:
            ranked = sorted(comps, key=lambda c: -float(measures_of(c).get(metric) or 0))
            return [c for c in ranked if float(measures_of(c).get(metric) or 0) > 0][:args.top]
        label = "files you touched" if args.changed else f"top {args.top} files"
        print(f"  most complex {label} (cognitive / cyclomatic / lines):")
        for c in top("cognitive_complexity"):
            v = measures_of(c)
            print(f"    {prefix}{c['path']}: {fmt_num(v.get('cognitive_complexity'))} / "
                  f"{fmt_num(v.get('complexity'))} / {fmt_num(v.get('ncloc'))}")
        dups = top("duplicated_lines_density")
        if dups:
            print(f"  most duplicated {label}:")
            for c in dups:
                print(f"    {prefix}{c['path']}: {fmt_num(measures_of(c).get('duplicated_lines_density'))}%")
        print("sonar-measures target={} {}".format(t["id"], " ".join(
            f"{k}={fmt_num(m.get(k))}" for k in MEASURE_KEYS.split(","))))
    return 0


NOT_ANALYSED_HINT = {".dart": "Dart", ".swift": "Swift", ".rb": "Ruby", ".scala": "Scala", ".c": "C",
                     ".h": "C/C++", ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".m": "Objective-C",
                     ".mm": "Objective-C++", ".rs": "Rust", ".ex": "Elixir", ".exs": "Elixir",
                     ".lua": "Lua", ".sh": "Shell", ".sql": "SQL", ".r": "R", ".groovy": "Groovy",
                     ".fs": "F#", ".clj": "Clojure", ".erl": "Erlang", ".zig": "Zig", ".pl": "Perl"}


def cmd_capabilities(args: argparse.Namespace) -> int:
    """What this server can do for this repository — read-only, nothing is changed."""
    cfg = load_project()
    tok = ensure_ready()
    status = api("GET", "/api/system/status")
    langs = api("GET", "/api/languages/list", {"ps": 0}, bearer=tok).get("languages", [])
    defs = api("GET", "/api/settings/list_definitions", bearer=tok).get("definitions", [])
    print(f"SonarQube {status.get('version', '?')} at {URL} — {len(langs)} languages: "
          + ", ".join(l["key"] for l in langs))

    # Repository files per Sonar language, from the server's own file-suffix settings.
    seg_to_lang = {}
    for l in langs:
        seg_to_lang[l["key"]] = l["key"]
        seg_to_lang[re.sub(r"[^a-z]", "", l["name"].lower())] = l["key"]
    suffix_keys = [d for d in defs if re.fullmatch(r"sonar\.[a-z]+\.file\.suffixes", d["key"])]
    try:
        values = api("GET", "/api/settings/values", {"keys": ",".join(d["key"] for d in suffix_keys)},
                     bearer=tok).get("settings", [])
    except urllib.error.HTTPError:
        values = []
    current = {s["key"]: s.get("value") or ",".join(s.get("values", [])) for s in values}
    suffix_to_lang: Dict[str, str] = {}
    for d in suffix_keys:
        lang = seg_to_lang.get(d["key"].split(".")[1])
        for sfx in (current.get(d["key"]) or d.get("defaultValue", "")).split(","):
            sfx = sfx.strip().lower()
            if sfx and lang:
                suffix_to_lang.setdefault(sfx if sfx.startswith(".") else "." + sfx, lang)
    code, listing = run(["git", "ls-files"], cwd=ROOT, timeout=60)
    counts: Dict[str, int] = {}
    missing: Dict[str, int] = {}
    for f in (listing.splitlines() if code == 0 else []):
        name = os.path.basename(f)
        sfx = os.path.splitext(name)[1].lower()
        lang = "docker" if name.startswith("Dockerfile") else suffix_to_lang.get(sfx)
        if lang:
            counts[lang] = counts.get(lang, 0) + 1
        elif sfx in NOT_ANALYSED_HINT:
            missing[sfx] = missing.get(sfx, 0) + 1
    print("Repository files this server analyses: " + (", ".join(
        f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])) or "none"))
    print("  (+ secrets in all text files; Kubernetes/CloudFormation/ARM detected by content in YAML/JSON)")
    if missing:
        print("NOT analysed by this server (needs native tools, see metrics.md): " + ", ".join(
            f"{NOT_ANALYSED_HINT[s]} ({s}) {n}" for s, n in sorted(missing.items(), key=lambda kv: -kv[1])))

    # Which analysable files no configured target has analysed yet (from the projects' file lists).
    analysed: set = set()
    seen_targets = 0
    for t in cfg.get("targets") or []:
        try:
            comps = []
            page = 1
            while True:
                res = api("GET", "/api/measures/component_tree",
                          {"component": t["key"], "metricKeys": "ncloc", "qualifiers": "FIL,UTS",
                           "ps": 500, "p": page}, bearer=tok)
                comps.extend(res.get("components", []))
                if page * 500 >= int(res.get("paging", {}).get("total", 0)) or not res.get("components"):
                    break
                page += 1
        except urllib.error.HTTPError:
            continue
        seen_targets += 1
        analysed.update(target_prefix(t) + c["path"] for c in comps if c.get("path"))
    if seen_targets:
        excluded = []  # (target prefix, glob) from each target's exclusion properties
        for t in cfg.get("targets") or []:
            props = t.get("properties", {})
            for k in ("sonar.exclusions", "sonar.test.exclusions"):
                excluded += [(target_prefix(t), g.strip()) for g in str(props.get(k, "")).split(",") if g.strip()]

        def on_purpose(f: str) -> bool:
            return f.startswith(".harness/") or any(
                f.startswith(pre) and fnmatch.fnmatch(f[len(pre):], g) for pre, g in excluded)

        gaps: Dict[str, List[str]] = {}
        for f in (listing.splitlines() if code == 0 else []):
            name = os.path.basename(f)
            lang = "docker" if name.startswith("Dockerfile") else suffix_to_lang.get(os.path.splitext(name)[1].lower())
            if lang and lang not in ("json", "xml", "text", "secrets") and f not in analysed and not on_purpose(f):
                gaps.setdefault(lang, []).append(f)
        if gaps:
            print("Analysable but not analysed by any target (extend a target's sources or add a target; "
                  "exclude on purpose otherwise):")
            for lang, files in sorted(gaps.items(), key=lambda kv: -len(kv[1])):
                dirs: Dict[str, int] = {}
                for f in files:
                    d = os.path.dirname(f) or "."
                    dirs[d] = dirs.get(d, 0) + 1
                top = ", ".join(f"{d}/ ({n})" for d, n in sorted(dirs.items(), key=lambda kv: -kv[1])[:4])
                print(f"  {lang} {len(files)}: {top}")
        else:
            print("Every analysable code file is analysed by a target.")

    # Metric rules and parent profiles for the languages present.
    mp = profile_cfg(cfg) or profile_cfg({})
    print("Code metrics per language (metric→rule.parameter=limit; nothing is activated by this command):")
    for lang in sorted(counts, key=lambda k: -counts[k]):
        rules, skipped = resolve_metric_rules(lang, tok, mp)
        if not rules and not skipped:
            continue
        profiles = api("GET", "/api/qualityprofiles/search", {"language": lang}, bearer=tok).get("profiles", [])
        builtin = [p["name"] + (" (default)" if p.get("isDefault") else "") for p in profiles if p.get("isBuiltIn")]
        print(f"  {lang}: " + " ".join(f"{label}→{rule_short(r['key'])}" + "".join(f".{k}={v}" for k, v in prm.items())
                                     for r, prm, label in rules))
        missing_metrics = [n for n, v in mp["limits"].items() if v not in (False, None)
                           and n not in {label for _, _, label in rules}]
        if missing_metrics:
            print(f"      no rule for: {', '.join(missing_metrics)}")
        for s in skipped:
            print(f"      skipped: {s}")
        print(f"      built-in profiles: {', '.join(builtin)}")

    # Report imports the server understands (coverage, test results, external linters).
    groups: Dict[str, List[str]] = {}
    for d in defs:
        if re.search(r"reports?Paths?$", d["key"], re.I):
            parts = d["key"].split(".")
            groups.setdefault(parts[1], []).append(".".join(parts[2:]))
    print("Report imports (sonar.<group>.<property>): coverage, test results, external linter findings:")
    for g in sorted(groups):
        print(f"  {g}: {', '.join(sorted(groups[g]))}")
    if "cs" in counts or "vbnet" in counts:
        print("  cs/vbnet: passed to dotnet-sonarscanner begin — sonar.cs.opencover.reportsPaths, "
              "sonar.cs.vstest.reportsPaths, sonar.cs.dotcover.reportsPaths (not listed by this API)")
    present = ",".join(sorted(counts)) or "cs"
    try:
        hs = api("GET", "/api/rules/search", {"languages": present, "types": "SECURITY_HOTSPOT", "ps": 1},
                 bearer=tok).get("total", 0)
    except urllib.error.HTTPError:
        hs = 0
    print(f"Security hotspot rules for these languages: {hs}"
          + (" — security findings arrive as issues and are gated like other issues" if not hs else
             " — hotspots are NOT gated by sonar.py yet; review them in the UI or via /api/hotspots/search"))
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    tok = stored_token()
    if args.scope not in ("user", "local"):
        raise CouldNotCheck("use --scope user or local; project scope would commit the token")
    cmd = ["claude", "mcp", "add", "sonarqube", "--scope", args.scope,
           "--env", f"SONARQUBE_TOKEN={tok}", "--env", f"SONARQUBE_URL={INTERNAL_URL}",
           "--", "docker", "run", "-i", "--rm", "--network", NETWORK,
           "-e", "SONARQUBE_TOKEN", "-e", "SONARQUBE_URL", "mcp/sonarqube"]
    if not args.register:
        shown = [c if not c.startswith("SONARQUBE_TOKEN=") else "SONARQUBE_TOKEN=<token from credentials.json>" for c in cmd]
        print(" ".join(shown))
        print("Re-run with --register to execute it (the token is then stored in Claude Code's MCP config).")
        return 0
    if not shutil.which("claude"):
        raise CouldNotCheck("claude CLI not found on PATH")
    code, out = run(cmd, timeout=60)
    print(tail(out, 5))
    return 0 if code == 0 else 3


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Local SonarQube sensor")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("up").set_defaults(fn=cmd_up)
    sub.add_parser("down").set_defaults(fn=cmd_down)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    sub.add_parser("capabilities").set_defaults(fn=cmd_capabilities)
    for name, fn in (("scan", cmd_scan), ("issues", cmd_issues)):
        p = sub.add_parser(name)
        p.add_argument("--target")
        p.add_argument("--changed", action="store_true")
        p.set_defaults(fn=fn)
    for name, fn in (("profile", cmd_profile), ("baseline", cmd_baseline)):
        p = sub.add_parser(name)
        p.add_argument("--target")
        p.set_defaults(fn=fn)
    p = sub.add_parser("measures")
    p.add_argument("--target")
    p.add_argument("--changed", action="store_true")
    p.add_argument("--top", type=int, default=8)
    p.set_defaults(fn=cmd_measures)
    p = sub.add_parser("mcp")
    p.add_argument("--register", action="store_true")
    p.add_argument("--scope", default="user")
    p.set_defaults(fn=cmd_mcp)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except CouldNotCheck as exc:
        print(f"SONAR COULD NOT CHECK: {exc}")
        return 3
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:400]
        print(f"SONAR COULD NOT CHECK: HTTP {exc.code} on {exc.url}: {body}")
        return 3
    except urllib.error.URLError as exc:
        print(f"SONAR COULD NOT CHECK: {exc}")
        return 3


if __name__ == "__main__":
    sys.exit(main())
