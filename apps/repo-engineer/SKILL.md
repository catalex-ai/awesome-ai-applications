---
name: repo-engineer
description: Set up Repo Engineer and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Takes a coding task in chat, does it on its own copy, tests it and hands you a branch. Use when someone wants to install, connect or change it.
---

# Set up Repo Engineer

Takes a coding task in chat, does it on its own copy, tests it and hands you a branch.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask which git repository it should work on, and check the folder exists. Find how that project runs its
   tests and suggest the command; it must work without internet. If it needs
   packages, install them in `~/catalex-agents/repo-engineer/repo` after step 3, once they agree. Leave `--test` out if there isn't one.
2. **Get a yes.** Tell them what it will be able to do: read the repository you choose, change code in its own copy, run the test command you set, look things up online, and add branches named agent/... to your repository. It has no way to push to GitHub.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- repo-engineer --repo ~/code/my-project --test "python3 -m pytest -q" --allow
   ```

   In a copy of the repository, run `./connect.sh repo-engineer --repo ~/code/my-project --test "python3 -m pytest -q" --allow` instead. It ends with a real reply from the agent,
   its ID, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Slack (recommended):** you hand it a bug from the thread where it was reported. It answers only the person who connected it.
   - **WhatsApp:** people message their own number and it answers there. One code to scan. Experimental.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link chats with it in a browser, with nothing to install.
   - **Only the CatalEx app for now:** just them.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
6. **Finish** with where to reach it and something to try: "the CSV export drops the last row, fix it".

## Limits to mention

- One job at a time.
- Tests that need the internet, a database or secrets won't pass in the sandbox.
- If the tests need installed packages, install them once in `~/catalex-agents/repo-engineer/repo`. They stay there between jobs.
- Limit who can message it: it changes code for whoever asks.

## Later

Its folder is `~/catalex-agents/repo-engineer`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
