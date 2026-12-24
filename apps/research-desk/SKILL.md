---
name: research-desk
description: Set up Research Desk and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Answers a question from several real sources, with links, and says what's still uncertain. Use when someone wants to install, connect or change it.
---

# Set up Research Desk

Answers a question from several real sources, with links, and says what's still uncertain.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: search the web and read files you send it.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- research-desk --allow
   ```

   In a copy of the repository, run `./connect.sh research-desk --allow` instead. It ends with a real reply from the agent,
   its ID, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Slack (recommended):** you tag it in a discussion, and the answer and its links land there. It answers only the person who connected it.
   - **WhatsApp:** people message their own number and it answers there. One code to scan. Experimental.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link chats with it in a browser, with nothing to install.
   - **Only the CatalEx app for now:** just them.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
5. **Finish** with where to reach it and something to try: "compare the three main heat pump subsidies in Germany right now".

## Limits to mention

- It can't get past logins or paywalls.
- Not legal, medical or financial advice.

## Later

Its folder is `~/catalex-agents/research-desk`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
