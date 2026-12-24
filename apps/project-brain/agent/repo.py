"""Git for this agent, reading only. It works on a copy of its own in data/repo.git, so your
folder, branches and remote are never changed, and nothing in the repository is ever run.

  python3 repo.py setup FOLDER
"""
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from collections import namedtuple
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import clean
from kit import clock, store
from kit.mcp import Refused

FRESH = 300  # seconds before looking for new commits again
BIGGEST = 400_000
SAFE = [w for c in ("core.fsmonitor=false", "core.hooksPath=/dev/null", "core.quotePath=false", "protocol.ext.allow=never",
                    "log.showSignature=false", "color.ui=false") for w in ("-c", c)]
PLAIN = ("--no-ext-diff", "--no-textconv", "--no-color")
Commit = namedtuple("Commit", "sha parents time author subject body")

SECRET = re.compile(r"(^|/)(\.env(\.(?!example$|sample$|template$)[^/]*)?|\.envrc|\.npmrc|\.pypirc|\.netrc|\.pgpass|\.htpasswd|id_(rsa|dsa|ecdsa|ed25519)[^/]*|"
                    r"[^/]*\.(pem|key|p8|p12|pfx|jks|keystore|kdbx|ovpn|tfstate|tfvars)(\.[^/]*)?|(client_)?secrets?(\.[^/]*)?\.(json|ya?ml|toml|ini|txt|env)|"
                    r"[^/]*(credentials?|service[-_]?account)[^/]*\.(json|ya?ml|toml|ini|txt|csv)|credentials)$|(^|/)\.(ssh|aws|gnupg)/", re.I)
VENDORED = re.compile(r"(^|/)(node_modules|bower_components|vendor|third[-_]party|site-packages|\.?venv|Pods|Carthage|dist|\.next|\.yarn|__pycache__|\.terraform)/|"
                      r"(^|/)(package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|Pipfile\.lock|Cargo\.lock|Gemfile\.lock|composer\.lock|go\.sum|Podfile\.lock)$|"
                      r"\.min\.(js|css)$|\.(map|snap)$", re.I)
BINARY = re.compile(r"\.(png|jpe?g|gif|webp|ico|icns|bmp|tiff?|pdf|zip|gz|tgz|bz2|xz|7z|rar|jar|war|class|so|dylib|dll|exe|a|o|wasm|pyc|woff2?|ttf|otf|eot|mp[34]|mov|avi|wav|ogg|sqlite3?|db|docx?|xlsx?|pptx?|parquet|onnx|pt)$", re.I)
SETTINGS = re.compile(r"\.(ya?ml|toml|ini|cfg|conf|properties|env|example|sample|template|log)$|(^|/)(Dockerfile|\.env)[^/]*$", re.I)


def skip(path):
    """Why a file is never opened, or an empty string."""
    return "may hold secrets" if SECRET.search(path) else "vendored or generated" if VENDORED.search(path) else "binary" if BINARY.search(path) else ""


def copy():
    return store.HOME / "data/repo.git"


def git(*args, at=None, timeout=120, data=None, raw=False):
    at = at or copy()
    if not at.exists():
        raise Refused("No repository is set up yet. On the Mac, run connect.sh again with --repo.")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k == "GIT_SSH_COMMAND"}
    env.setdefault("GIT_SSH_COMMAND", "ssh -oBatchMode=yes")
    env.update(GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/usr/bin/false", GIT_OPTIONAL_LOCKS="0", GIT_LITERAL_PATHSPECS="1", LC_ALL="C")
    try:
        done = subprocess.run(["git", *SAFE, "--no-pager", "-C", str(at), *args], input=data, capture_output=True, env=env, timeout=timeout,
                              **({"stdin": subprocess.DEVNULL} if data is None else {}))
    except subprocess.TimeoutExpired:
        raise Refused("Git took too long.") from None
    if done.returncode > 1 or (done.returncode and done.stderr):
        raise Refused("Git refused that: " + clean.text(done.stderr.decode(errors="replace").strip())[-300:])
    return done.stdout if raw else done.stdout.decode(errors="replace")


@contextlib.contextmanager
def alone(name):
    """One chat at a time in here."""
    (store.HOME / "data").mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(store.HOME / "data" / f"{name}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def exists(ref):
    return git("rev-parse", "--verify", "--quiet", "--end-of-options", ref + "^{commit}").strip()


def refresh(force=False):
    """Bring the copy up to date: from the folder on this Mac, then from its own remote. Returns a warning, or nothing."""
    with alone("repo"):
        if not force and time.time() - float(store.setting("fetched") or 0) < FRESH:
            return store.setting("fetch_warning") or ""
        source, warning = Path(json.loads((store.HOME / "repo.json").read_text())["source"]), ""
        get = ("fetch", "--quiet", "--prune", "--update-shallow", "--no-recurse-submodules", "--no-write-fetch-head", "--no-auto-maintenance")
        try:
            git(*get, "--", str(source), "+refs/heads/*:refs/heads/*")
            origin = git("config", "--get", "remote.origin.url", at=source).strip()
            # The branches your own clone follows, so a clone of one branch stays small.
            follows = [r for r in git("config", "--get-all", "remote.origin.fetch", at=source).split() if re.fullmatch(r"\+refs/heads/[^:]+:refs/remotes/origin/[^:]+", r)]
            named = git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", at=source).strip().split("refs/remotes/origin/", 1)[-1]
            here = git("symbolic-ref", "--quiet", "--short", "HEAD", at=source).strip()
            store.setting("default_branch", named or here or "main")
            store.setting("origin", clean.text(origin))
        except Refused:
            origin, warning = "", "The repository folder on this Mac can't be read, so this may be old."
        if origin:
            if origin.startswith((".", "/", "~")):
                origin = str((source / Path(origin).expanduser()).resolve())
            try:
                git(*get, "--", origin, *(follows or ["+refs/heads/*:refs/remotes/origin/*"]))
            except Refused:
                warning = "I couldn't reach the repository's remote, so this is what this Mac already has."
                if not git("for-each-ref", "--count=1", "refs/remotes/origin/"):
                    git(*get, "--", str(source), "+refs/remotes/origin/*:refs/remotes/origin/*")
        store.setting("fetched", time.time())
        store.setting("fetch_warning", warning)
        return warning


def partial():
    return (copy() / "shallow").exists()


def branch():
    return store.setting("branch") or store.setting("default_branch") or "main"


def head():
    """The newest commit of the followed branch: the remote's, or this Mac's when that is further ahead."""
    remote, local = exists(f"refs/remotes/origin/{branch()}"), exists(f"refs/heads/{branch()}")
    if remote and local and remote != local and git("merge-base", remote, local).strip() == remote:
        return local
    return remote or local or _missing(branch())


def _missing(name):
    raise Refused(f"There is no branch, tag or commit called {name}.")


def commit(name):
    """A full commit ID, so a name can never be read as an option."""
    name = name.strip()
    if not name or name.startswith("-") or not name.isprintable():
        _missing(name or "that")
    return exists(name) or exists(f"refs/remotes/origin/{name}") or _missing(name)


def tree(sha, *paths):
    """({path: blob} of the files worth reading, {path: why} of the others)."""
    good, others = {}, {}
    for row in git("ls-tree", "-r", "-z", "-l", "--full-tree", sha, "--", *paths).split("\0"):
        if row:
            about, path = row.split("\t", 1)
            mode, _, blob, size = about.split()
            why = "link or submodule" if mode not in ("100644", "100755") else skip(path) or ("very large" if int(size) > BIGGEST else "")
            if why:
                others[path] = why
            else:
                good[path] = blob
    return good, others


def decode(data, path):
    """Clean text whose line numbers match an editor's, or None for binary data."""
    if b"\0" in data[:8000]:
        return None
    value = re.sub("[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]", " ", data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", " "))
    return clean.text(value, plain=bool(SETTINGS.search(path)))


def contents(files):
    """(path, text or None) for each path: blob, read in groups."""
    todo = list(files.items())
    for start in range(0, len(todo), 200):
        group = todo[start:start + 200]
        out, at = git("cat-file", "--batch", data="".join(f"{b}\n" for _, b in group).encode(), raw=True), 0
        for path, _ in group:
            end = out.index(b"\n", at)
            size = int(out[at:end].split()[-1])
            yield path, decode(out[end + 1:end + 1 + size], path)
            at = end + size + 2


def text(sha, path):
    path = path.strip().lstrip("/")
    good, others = tree(sha, path) if path else ({}, {})
    if path in others:
        raise Refused(f"I don't open {path}: {others[path]}.")
    if path not in good:
        raise Refused(f"There is no file {path} at {sha[:9]}.")
    value = next(contents({path: good[path]}))[1]
    if value is None:
        raise Refused(f"I don't open {path}: binary.")
    return value


def log(*what, most=500):
    """Commits, newest first. `what` is made of commit IDs, never of names."""
    out = git("log", f"--max-count={most}", "--format=%H%x1f%P%x1f%ct%x1f%an%x1f%s%x1f%b%x1e", *what)
    return [Commit(p[0], p[1].split(), int(p[2]), p[3], clean.text(p[4]), clean.text(p[5].strip()))
            for p in (row.strip("\n").split("\x1f") for row in out.split("\x1e")) if len(p) == 6]


def moment(value, end=False):
    """A date or date and time where the owner is, as seconds."""
    try:
        when = datetime.fromisoformat(value.strip())
    except ValueError:
        raise Refused("Use a date such as 2027-01-05, or 2027-01-05T09:30.") from None
    if end and len(value.strip()) == 10:
        when = when.replace(hour=23, minute=59, second=59)
    return (when if when.tzinfo else when.replace(tzinfo=clock.zone(clock.local_zone()))).timestamp()


def when(seconds):
    return f"{datetime.fromtimestamp(seconds, clock.zone(clock.local_zone())):%Y-%m-%d %H:%M}"


def as_of(sha, seconds):
    """What the branch was at a moment, or "" before its first commit."""
    return git("rev-list", "--max-count=1", "--first-parent", f"--before={int(seconds)}", sha).strip()


def changed(sha):
    """Paths a commit changed; for a merge, against the branch it went into."""
    return [p for p in git("diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "-z", "-m", "--first-parent", sha).split("\0") if p]


def patch(sha, path="", most=30_000):
    paths = [p for p in changed(sha) if not path or p == path or p.startswith(path.rstrip("/") + "/")]
    wanted = [p for p in paths if not skip(p)]
    left = [f"{p}: {skip(p)}" for p in paths if skip(p)]
    out = git("diff-tree", "--root", "--no-commit-id", "-r", "-p", "-m", "--first-parent", *PLAIN, sha, "--", *wanted) if wanted else ""
    out = "".join(clean.text(part, plain=bool(SETTINGS.search(part.split("\n", 1)[0]))) for part in re.split(r"(?m)^(?=diff --git )", out))
    if len(out) > most:
        out = out[:most] + "\n[Cut here. Ask for one path at a time. Changed: " + ", ".join(wanted)[:3000] + "]"
    return out + ("\nNot shown: " + "; ".join(left[:30]) if left else "")


def setup(folder):
    folder, file = Path(folder).resolve(), store.HOME / "repo.json"
    old = json.loads(file.read_text())["source"] if file.exists() else str(folder)
    if old != str(folder):
        raise SystemExit(f"This agent already works on {old}. For another repository, install a second one with --to.")
    file.write_text(json.dumps({"source": str(folder)}) + "\n")
    if not copy().exists():
        with alone("repo"):
            git("init", "--quiet", "--bare", "--template=", str(copy()), at=store.HOME)
    warning = refresh(force=True)
    if Path(__file__).with_name("index.py").exists():
        import index
        with index.ready():
            pass
    print(warning or f"Read {branch()} at {head()[:9]}.")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "setup":
        raise SystemExit(__doc__)
    try:
        setup(sys.argv[2])
    except Refused as problem:
        raise SystemExit(str(problem)) from None
