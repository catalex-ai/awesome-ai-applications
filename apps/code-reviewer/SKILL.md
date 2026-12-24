---
name: code-reviewer
description: Set up Code Reviewer and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Reviews a branch, a diff or a public pull request and reports only real problems. Use when someone wants to install, connect or change it.
---

# Set up Code Reviewer

Reviews a branch, a diff or a public pull request and reports only real problems.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask which git repository it should work on, and check the folder exists.
2. **Get a yes.** Tell them what it will be able to do: read the repository you choose and open public web pages. It can't change code.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- code-reviewer --repo ~/code/my-project --allow
   ```

   In a copy of the repository, run `./connect.sh code-reviewer --repo ~/code/my-project --allow` instead. It ends with a real reply from the agent,
   its ID, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Slack (recommended):** you tag it in the thread where a pull request is posted, and its answer lands there for everyone to read. It answers only the person who connected it.
   - **WhatsApp:** people message their own number and it answers there. One code to scan. Experimental.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link chats with it in a browser, with nothing to install.
   - **Only the CatalEx app for now:** just them.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
6. **Finish** with where to reach it and something to try: "review feature/checkout against main".

## Limits to mention

- It sees branches your computer has. Run `git fetch` first for a teammate's branch.
- For a private pull request, name its branch instead of pasting the link.
- It doesn't run your tests or post on GitHub.

## Later

Its folder is `~/catalex-agents/code-reviewer`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
