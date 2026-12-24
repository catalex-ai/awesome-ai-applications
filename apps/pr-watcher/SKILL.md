---
name: pr-watcher
description: Set up PR Watcher and connect it to Slack, WhatsApp, Google Chat or a web link through CatalEx. Watches GitHub repositories, reviews each new version of a pull request once, messages the real problems with a digest of who is waited on, and posts comments only after the owner approves the text. Use when someone wants to install, connect or change it.
---

# Set up PR Watcher

Watches pull requests on GitHub, reviews each new version once, and tells you the real problems and who is waited on.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read pull requests and code in the GitHub repositories they name, message them at the times they set, and post a comment only after they approve its exact text.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- pr-watcher --allow
   ```

   In a copy of the repository, run `./connect.sh pr-watcher --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **For private repositories, or more than a few pull requests, add a key.** They run this themselves, so the key never passes through you or a chat:

   ```bash
   cd ~/catalex-agents/pr-watcher && python3 github.py setup
   ```

   It prints the steps. Pull requests: Read-only is enough unless they want it to post comments.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Slack (recommended):** they message it or tag it in a thread. It answers only the person who connected it.
   - **WhatsApp:** they message their own number and it answers there. One code to scan. Experimental.
   - **Google Chat:** the same as Slack, on Google Workspace. It answers only the person who connected it.
   - **Web link:** a chat in a browser. Others who open it get no answers without an owner code.
   - **Only the CatalEx app for now:** just them. Messages at set times do not arrive there.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start.
6. **Give them the owner code.** They send it to the agent once, from the chat they will use. It works one time. For another chat,
   `python3 kit/clock.py owner-code` in its folder prints a new one. In a group or thread, everyone there could then use the agent.
7. **Finish** with where to reach it and something to try: "watch OWNER/NAME, then: what's waiting on whom?".

## Limits to mention

- It reads code; it doesn't run it or the tests.
- Without a key GitHub allows 60 requests an hour, shared by everything on your network, which is enough for a small repository. With one it is 5,000.
- It checks at set times, up to 12 a day, up to 3 reviews each time. It isn't instant.
- Drafts are reviewed once they are ready. In a very large pull request it sees the first 300 files.

## Later

Its folder is `~/catalex-agents/pr-watcher`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
