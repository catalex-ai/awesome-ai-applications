---
name: data-analyst
description: Set up Data Analyst and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Send a spreadsheet, ask a question in plain words, get an exact answer and a chart. Use when someone wants to install, connect or change it.
---

# Set up Data Analyst

Send a spreadsheet, ask a question in plain words, get an exact answer and a chart.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read the data files you send it and query them with its own read-only script.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- data-analyst --allow
   ```

   In a copy of the repository, run `./connect.sh data-analyst --allow` instead. It ends with a real reply from the agent,
   its ID, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Slack (recommended):** you tag it in a thread, and the numbers land there for everyone to read. It answers only the person who connected it.
   - **WhatsApp:** people message their own number and it answers there. One code to scan. Experimental.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link chats with it in a browser, with nothing to install.
   - **Only the CatalEx app for now:** just them.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
5. **Finish** with where to reach it and something to try: "which region grew most since January?".

## Limits to mention

- Excel files need exporting as CSV first.
- Everyone who can message it can ask about files in `data`, and attachments are kept in its folder.

## Later

Its folder is `~/catalex-agents/data-analyst`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
