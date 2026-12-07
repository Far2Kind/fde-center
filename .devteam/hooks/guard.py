#!/usr/bin/env python3
"""PreToolUse guard for crew sessions (owner decision 2026-12-07, standards SAFE-01, SAFE-05, TOOL-01).
    Claude Code hook: reads the tool call JSON on stdin; exit 2 with a reason on stderr blocks the call, exit 0 allows it.
    python3 .devteam/hooks/guard.py --selftest
Blocks, anywhere in a command (chained with &&, ||, ;, | or a subshell, which settings deny patterns miss):
  - git push to main, master or production (any refspec form), --mirror, --delete of those branches
  - force pushes: --force, -f, --force-with-lease, --force-if-includes, a +refspec
  - --no-verify on any git command (it skips the pre-push hook)
  - changing core.hooksPath to anything but .devteam/githooks
  - rm with both recursive and force flags (rm -rf, -fr, -r -f, --recursive --force)
  - reading, editing or writing .env files (.env, .env.local, ...; .env.example is allowed), in Bash and in Read/Edit/Write
Per-role crew tools: when the call comes from a crew sub-agent (hook input agent_type "myr-<role>", or env MYR_ROLE),
running .devteam/tools/<x>.py that is not in that role's runtime.json tools (plus shared tools and the read-only helpers
listed in ALWAYS) is blocked. The Lead (no role) is not limited by this rule.
Fail closed on unreadable input for Bash; never crash the session on a missing runtime.json (the role rule is skipped).
"""
import json, os, re, shlex, sys

PROTECTED = ("main", "master", "production")
ALWAYS = {"brief", "state_build", "codemap", "grounding", "knowledge"}
ENV_FILE = re.compile(r"(^|[/\s'\"=<>])\.env(\.(?!example\b)[A-Za-z0-9_.-]+)?(?=$|[\s'\";|&)<>])")


def _split(cmd):
    """Simple commands from a shell line: split on ; && || | & newlines and $( ) or backticks."""
    parts = re.split(r"\|\||&&|[;|&\n]|\$\(|`|\(|\)", cmd)
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        try:
            out.append(shlex.split(p))
        except ValueError:
            out.append(p.split())
    return out


def _strip_env(words):
    while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
        words = words[1:]
    while words and words[0] in ("sudo", "env", "command", "exec", "nohup", "time"):
        words = words[1:]
    return words


def _git_args(words):
    """Arguments after `git` and its global options, or None."""
    if not words or os.path.basename(words[0]) != "git":
        return None
    i = 1
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
    return words[i:]


def _ref_target(spec):
    spec = spec.lstrip("+")
    dst = spec.split(":", 1)[1] if ":" in spec else spec
    dst = dst.replace("refs/heads/", "")
    return dst


def _env_token(tok):
    """A word that names a .env file (quoted prose with spaces, such as a commit message, does not count)."""
    if not tok or any(c.isspace() for c in tok):
        return False
    for piece in re.split(r"[<>=]", tok):
        if piece and check_path(piece.strip("'\"")):
            return True
    return False


def check_bash(cmd):
    for w in _split(cmd):
        if any(_env_token(x) for x in w):
            return "touches a .env file (secrets stay out of the model, SAFE-05)"
        w = _strip_env(w)
        if not w:
            continue
        g = _git_args(w)
        if g is not None:
            if "--no-verify" in g:
                return "git --no-verify skips the crew's hooks"
            if g[:1] == ["config"] and any("hookspath" in x.lower() for x in g):
                val = [x for x in g[1:] if not x.startswith("-") and "hookspath" not in x.lower()]
                if not val or not val[-1].rstrip("/").endswith(".devteam/githooks"):
                    return "core.hooksPath may only point to .devteam/githooks"
            if g[:1] == ["push"]:
                args = g[1:]
                if any(a in ("--force", "-f", "--force-with-lease", "--force-if-includes", "--mirror") or a.startswith("--force-with-lease=")
                       or (re.match(r"^-[a-zA-Z]*f[a-zA-Z]*$", a)) for a in args):
                    return "force push is blocked (SAFE-01)"
                pos = [a for a in args if not a.startswith("-")]
                specs = pos[1:] if len(pos) > 1 else []
                if any(s.startswith("+") for s in specs):
                    return "force push (+refspec) is blocked (SAFE-01)"
                if any(_ref_target(s) in PROTECTED for s in specs):
                    return "push to main, master or production is blocked; work on devteam (SAFE-01)"
                if "--all" in args:
                    return "git push --all would push main; push devteam by name"
            continue
        if os.path.basename(w[0]) == "rm":
            flags = "".join(x[1:] for x in w[1:] if x.startswith("-") and not x.startswith("--"))
            longs = [x for x in w[1:] if x.startswith("--")]
            rec = "r" in flags.lower() or "--recursive" in longs
            force = "f" in flags or "--force" in longs
            if rec and force:
                return "rm -rf is blocked; delete named files, or ask the owner (SAFE-01)"
    return None


def check_path(path):
    base = os.path.basename(path or "")
    if base == ".env" or (base.startswith(".env.") and base != ".env.example"):
        return "a .env file holds secrets; it never reaches the model (SAFE-05)"
    return None


def role_tools(root, role):
    try:
        rt = json.load(open(os.path.join(root, ".devteam", "runtime.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    r = rt.get("roles", {}).get(role)
    if r is None:
        return None
    return set(r.get("tools", [])) | set(rt.get("shared", {}).get("tools", [])) | ALWAYS


def check_role(cmd, role, root):
    if not role or role == "lead":
        return None
    allowed = role_tools(root, role)
    if allowed is None:
        return None
    for t in re.findall(r"\.devteam/tools/([A-Za-z0-9_]+)\.py", cmd):
        if t not in allowed:
            return "%s.py is not in the %s role's tools (runtime.json); ask the Lead" % (t, role)
    return None


def decide(ev, env=None):
    env = os.environ if env is None else env
    tool = ev.get("tool_name") or ""
    ti = ev.get("tool_input") or {}
    if tool == "Bash":
        cmd = ti.get("command") or ""
        why = check_bash(cmd)
        if why:
            return why
        at = str(ev.get("agent_type") or "")
        role = at[4:] if at.startswith("myr-") else env.get("MYR_ROLE", "")
        root = env.get("CLAUDE_PROJECT_DIR") or ev.get("cwd") or os.getcwd()
        if not os.path.isfile(os.path.join(root, ".devteam", "runtime.json")):
            root = env.get("MYR_ROOT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
        return check_role(cmd, role, root)
    if tool in ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit"):
        return check_path(ti.get("file_path") or ti.get("notebook_path") or "")
    if tool in ("Grep", "Glob"):
        return check_path(ti.get("path") or "") or (check_path(ti.get("pattern") or "") if tool == "Glob" else None)
    return None


def selftest():
    ok = 0; bad = []

    def t(name, cond):
        nonlocal ok
        (bad.append(name) if not cond else None); ok += bool(cond)
    B = lambda c, **k: decide({"tool_name": "Bash", "tool_input": {"command": c}, **k}, env={})
    for c in ["git push origin main", "cd x && git push origin HEAD:main", "git push origin devteam:production", "git -C repo push origin main",
              "git push --force origin devteam", "git push -f", "git push origin +devteam", "git push --force-with-lease origin devteam",
              "true; git push origin refs/heads/main", "git push --mirror origin", "git push --all", "git commit --no-verify -m x",
              "git config core.hooksPath /dev/null", "rm -rf /tmp/x", "rm -fr x", "rm -r -f x", "rm --recursive --force x",
              "cat .env", "cp .env.local /tmp/y", "echo $(cat ../.env)", "FOO=1 git push origin main", "sudo rm -Rf x"]:
        t("blocks: " + c, B(c))
    t("blocks redirect into .env", B("echo x > .env") and B("source .env.local"))
    for c in ['git commit -m "block rm -rf and .env access"', "git push origin devteam", "git push -u origin devteam", "git push origin crew-log", "git status", "rm -r build",
              "rm -f a.txt", "cat .env.example", "git config core.hooksPath .devteam/githooks", "echo main", "grep -r environment .",
              "python3 .devteam/tools/push_guard.py push . --branch devteam", "git log origin/main --oneline"]:
        t("allows: " + c, not B(c))
    t("Read .env blocked", decide({"tool_name": "Read", "tool_input": {"file_path": "/r/.env"}}, env={}))
    t("Edit .env.production blocked", decide({"tool_name": "Edit", "tool_input": {"file_path": "/r/.env.production"}}, env={}))
    t("Read .env.example allowed", not decide({"tool_name": "Read", "tool_input": {"file_path": "/r/.env.example"}}, env={}))
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if os.path.isfile(os.path.join(root, ".devteam", "runtime.json")):
        e = {"MYR_ROOT": root}
        t("qa may run test_gate", not decide({"tool_name": "Bash", "agent_type": "myr-qa", "tool_input": {"command": "python3 .devteam/tools/test_gate.py ."}, "cwd": "/nowhere"}, env=e))
        t("qa may not run autoship", decide({"tool_name": "Bash", "agent_type": "myr-qa", "tool_input": {"command": "python3 .devteam/tools/autoship.py plan s"}, "cwd": "/nowhere"}, env=e))
        t("MYR_ROLE works too", decide({"tool_name": "Bash", "tool_input": {"command": "python3 .devteam/tools/autoship.py plan s"}, "cwd": "/nowhere"}, env=dict(e, MYR_ROLE="design")))
        t("lead is not limited", not decide({"tool_name": "Bash", "tool_input": {"command": "python3 .devteam/tools/autoship.py plan s"}, "cwd": "/nowhere"}, env=e))
    print("guard selftest: %d/%d pass%s" % (ok, ok + len(bad), "" if not bad else "; FAIL: " + "; ".join(bad)))
    return 0 if not bad else 1


def main():
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    raw = sys.stdin.read()
    try:
        ev = json.loads(raw or "{}")
    except ValueError:
        print("guard: unreadable hook input", file=sys.stderr)
        return 2
    why = decide(ev)
    if why:
        print("Blocked by crew guard: " + why, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
