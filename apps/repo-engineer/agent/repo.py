"""Git for Repo Engineer. Work happens in a private copy; finished work is handed
over as an agent/... branch in your repository. It never touches your checked-out
files, your other branches or your remote.

  python3 repo.py start NAME [BASE]   get the latest BASE and begin a branch agent/NAME
  python3 repo.py status              what has changed so far
  python3 repo.py diff                the change so far
  python3 repo.py drop                throw away unsaved changes, once the person agreed
  python3 repo.py test                run the owner's test command
  python3 repo.py save "MESSAGE"      commit everything and hand over the branch
  python3 repo.py branches            branches in the owner's repository
  python3 repo.py log                 the last 20 commits
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "repo.json"
COPY = HERE / "repo"
LIMIT = 30_000


def stop(message):
    print(message)
    sys.exit(1)


def config():
    return json.loads(CONFIG.read_text())


def git(*args, cwd=COPY):
    done = subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "--no-pager", *args],
                          cwd=cwd, capture_output=True, text=True, errors="replace")
    if done.returncode:
        stop((done.stderr or done.stdout).strip()[-800:] or "git refused that.")
    return done.stdout


def branch():
    if not (COPY / ".git").is_dir():
        stop("Nothing started yet. Run: python3 repo.py start NAME")
    name = git("branch", "--show-current").strip()
    if not name.startswith("agent/"):
        stop("Not on an agent/ branch. Start again with: python3 repo.py start NAME")
    return name


def start(name, base=None):
    source = config()["source"]
    name = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:50] or stop("Give the branch a short name.")
    if not (COPY / ".git").is_dir():
        stop("The private copy is missing. The owner needs to run the setup again with --repo.")
    if git("for-each-ref", f"refs/heads/agent/{name}", cwd=source):
        stop(f"agent/{name} already exists. Pick another name.")
    if git("status", "--porcelain"):
        stop("The last job has unsaved changes. Save it first, or ask the person whether to drop it (python3 repo.py drop).")
    if base is None:
        base = git("rev-parse", "--abbrev-ref", "HEAD", cwd=source).strip()
    git("fetch", "--quiet", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*")
    if not git("for-each-ref", f"refs/remotes/origin/{base}"):
        stop(f"There is no branch called {base}.")
    git("switch", "--quiet", "--no-track", "-C", f"agent/{name}", f"refs/remotes/origin/{base}")
    return f"Working in repo/ on agent/{name}, from {base}."


def drop():
    name = branch()
    git("reset", "--quiet", "--hard")
    git("clean", "-fdq")  # ignored files, such as installed packages, stay
    return f"Dropped the unsaved work on {name}."


def setup(source, test_command=""):
    """Run once by the owner's installer. The copy is made here because Claude Code's
    sandbox rightly stops an agent from writing git's own settings and hooks."""
    source = str(Path(source).resolve())
    old = config() if CONFIG.exists() else {}
    if COPY.exists() and old.get("source") != source:
        stop(f"{COPY} is a copy of another repository. Move it away first.")
    if not COPY.exists():
        git("clone", "--quiet", "--no-hardlinks", "--no-recurse-submodules", "--", source, str(COPY), cwd=HERE)
    CONFIG.write_text(json.dumps({"source": source, "test": test_command or old.get("test", "")}) + "\n")


def save(message):
    name = branch()
    git("add", "--all")
    if not git("status", "--porcelain") and not git("log", "--oneline", "HEAD", "--not", "--remotes=origin"):
        stop("Nothing changed, so there is nothing to save.")
    if git("status", "--porcelain"):
        git("-c", "user.name=Repo Engineer", "-c", "user.email=repo-engineer@localhost", "commit", "--quiet", "-m", message)
    git("push", "--quiet", "origin", f"HEAD:refs/heads/{name}")
    return f"Handed over as {name}.\n" + git("show", "--stat=120", "--format=%h %s", "HEAD")


def untracked():
    return set(git("ls-files", "-z", "--others", "--exclude-standard").split("\0")) - {""}


def test():
    branch()
    before = untracked()
    command = config().get("test") or stop("No test command is set. Say the change is untested.")
    try:
        done = subprocess.run(command, shell=True, cwd=COPY, capture_output=True, text=True, errors="replace", timeout=480)
    except subprocess.TimeoutExpired:
        stop("The tests took longer than 8 minutes and were stopped.")
    finally:  # caches and reports the run left behind don't belong in the branch
        for name in untracked() - before:
            (COPY / name).unlink(missing_ok=True)
    return f"{(done.stdout + done.stderr)[-LIMIT:]}\n{'PASSED' if done.returncode == 0 else f'FAILED (exit {done.returncode})'}: {command}"


def main(argv):
    command, args = (argv[0], argv[1:]) if argv else ("", [])
    if command == "setup" and len(args) in (1, 2):
        setup(*args)
        return
    if command == "start" and len(args) in (1, 2):
        text = start(*args)
    elif command == "status" and not args:
        text = f"{branch()}\n" + (git("status", "--short") or "No unsaved changes.")
    elif command == "diff" and not args:
        branch()
        git("add", "--all", "--intent-to-add")
        text = git("diff", "--no-ext-diff", "--no-textconv", "HEAD") or "No unsaved changes."
    elif command == "test" and not args:
        text = test()
    elif command == "save" and len(args) == 1:
        text = save(args[0])
    elif command == "drop" and not args:
        text = drop()
    elif command == "branches" and not args:
        text = git("for-each-ref", "--sort=-committerdate", "--count=30", "--format=%(refname:short)  %(committerdate:relative)", "refs/heads", cwd=config()["source"])
    elif command == "log" and not args:
        text = git("log", "-20", "--format=%h %ad %s", "--date=short", cwd=config()["source"])
    else:
        stop(__doc__)
    print(text[:LIMIT])


if __name__ == "__main__":
    main(sys.argv[1:])
