"""GitHub, through a key of this agent's own. Public repositories work without one.

  python3 github.py setup | status | forget

The key is a fine-grained personal access token, limited to the repositories you pick. It is
kept in the Keychain. This agent never uses the sign-in of git or gh on this Mac.
"""
import getpass
import re
import sys
from pathlib import Path
from urllib.parse import quote

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import keys, store, web
from kit.mcp import Refused

API = "https://api.github.com"
PAGE = 100


def why(status, signed_in):
    if status == 401:
        return "GitHub no longer accepts the saved key. On the Mac, in this agent's folder, run: python3 github.py setup"
    if status in (403, 429):
        return "GitHub refused that: either the hourly limit is used up, or the key may not do it." if signed_in else \
            "GitHub's limit for reading without a key (60 requests an hour) is probably used up. It resets within the hour, or add a key: python3 github.py setup"
    if status in (301, 307):
        return "That repository has moved. Watch it under its new name."
    if status == 404:
        return "GitHub can't find that" + (", or the key doesn't cover that repository." if signed_in else ". If it is private, add a key: python3 github.py setup")
    return ""


def signed_in():
    return bool(keys.load("github"))


def ask(method, path, body=None, raw=False, token=None, **query):
    token = token or (keys.load("github") or {}).get("token")
    headers = {"Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "pr-watcher"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        return web.ask("GitHub", method, API + quote(path), headers, query=query or None, body=body, raw=raw)
    except web.Failed as problem:
        raise web.Failed(why(problem.status, bool(token)) or str(problem), problem.status) from None


def pages(path, most=500, **query):
    found = []
    for page in range(1, most // PAGE + 1):
        some = ask("GET", path, per_page=PAGE, page=page, **query)
        found += some
        if len(some) < PAGE:
            break
    return found


def name(text):
    """owner/name from a name or a github.com link."""
    match = re.fullmatch(r"(?:https?://github\.com/)?([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/.*)?", text.strip())
    if not match or {match[1], match[2]} & {".", ".."}:
        raise Refused("Give a GitHub repository such as octocat/hello-world.")
    return f"{match[1]}/{match[2]}"


def setup():
    print("1. Open https://github.com/settings/personal-access-tokens/new")
    print("2. Pick an expiry date, and under Repository access choose only the repositories to watch.")
    print("3. Under Permissions, Repository: Contents = Read-only, Pull requests = Read-only.")
    print("   To let it post comments you approve, choose Read and write for Pull requests instead.")
    token = getpass.getpass("4. Paste the token (it stays hidden): ").strip()
    if not token.startswith("github_pat_"):
        raise SystemExit("That isn't a fine-grained token: it starts with github_pat_")
    login = ask("GET", "/user", token=token)["login"]
    keys.save("github", {"token": token})
    store.setting("login", login)
    print(f"Connected as {login}.")


def main(argv):
    command = argv[0] if argv else ""
    if command == "setup":
        setup()
    elif command == "status":
        print(f"connected as {ask('GET', '/user')['login']}" if keys.load("github") else "no key: public repositories only")
    elif command == "forget":
        keys.forget("github")
        store.setting("login", "")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refused as problem:
        raise SystemExit(str(problem)) from None
