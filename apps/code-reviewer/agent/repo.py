"""Read-only git for Code Reviewer. It can look at one repository and change nothing.

  python3 repo.py branches            recent branches, newest first
  python3 repo.py log [REF]           the last 30 commits
  python3 repo.py files BASE HEAD     what a branch changed, with line counts
  python3 repo.py diff BASE HEAD [PATH]
  python3 repo.py show COMMIT
  python3 repo.py file REF PATH       a whole file as it is on that branch
  python3 repo.py find REF TEXT       lines containing TEXT on that branch
"""
import json
import subprocess
import sys
from pathlib import Path

CONFIG = Path(__file__).with_name("repo.json")
LIMIT = 60_000


def stop(message):
    print(message)
    sys.exit(1)


def git(*args):
    source = json.loads(CONFIG.read_text())["source"]
    done = subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "--no-pager", "-C", source, *args],
        capture_output=True, text=True, errors="replace")
    if done.returncode > 1 or (done.returncode and done.stderr):
        stop(done.stderr.strip()[:500] or "git refused that.")
    return done.stdout


def ref(name):
    """A commit ID, so a name can never be read as an option."""
    if name.startswith("-"):
        stop(f"{name!r} isn't a branch or commit.")
    return git("rev-parse", "--verify", "--quiet", "--end-of-options", name + "^{commit}").strip() or stop(f"No branch or commit called {name}.")


def run(command, args):
    plain = ("--no-ext-diff", "--no-textconv", "--no-color")
    if command == "branches" and not args:
        return git("for-each-ref", "--sort=-committerdate", "--count=30",
                   "--format=%(refname:short)  %(committerdate:relative)  %(authorname)  %(subject)", "refs/heads", "refs/remotes")
    if command == "log" and len(args) <= 1:
        return git("log", "-30", "--format=%h %ad %an: %s", "--date=short", ref(args[0] if args else "HEAD"))
    if command == "files" and len(args) == 2:
        return git("diff", *plain, "--stat=160", f"{ref(args[0])}...{ref(args[1])}")
    if command == "diff" and len(args) in (2, 3):
        return git("diff", *plain, f"{ref(args[0])}...{ref(args[1])}", "--", *args[2:])
    if command == "show" and len(args) == 1:
        return git("show", *plain, ref(args[0]))
    if command == "file" and len(args) == 2:
        return git("cat-file", "blob", f"{ref(args[0])}:{args[1]}")
    if command == "find" and len(args) == 2:
        return git("grep", "-n", "-I", "--no-color", "-F", "-e", args[1], ref(args[0])) or "Nothing found."
    stop(__doc__)


def main(argv):
    if len(argv) >= 2 and argv[0] == "setup":
        CONFIG.write_text(json.dumps({"source": str(Path(argv[1]).resolve())}) + "\n")
        return
    if not argv:
        stop(__doc__)
    text = run(argv[0], argv[1:])
    print(text[:LIMIT] or "Nothing to show.")
    if len(text) > LIMIT:
        print(f"\n[Cut at {LIMIT} characters. Ask for one PATH at a time.]")


if __name__ == "__main__":
    main(sys.argv[1:])
