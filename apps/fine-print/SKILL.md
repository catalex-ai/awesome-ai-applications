---
name: fine-print
description: Set up Fine Print and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Send a contract, a lease or a policy. It explains what you're agreeing to and what to push back on. Use when someone wants to install, connect or change it.
---

# Set up Fine Print

Send a contract, a lease or a policy. It explains what you're agreeing to and what to push back on.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read the documents you send it. It has no internet access.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- fine-print --allow
   ```

   In a copy of the repository, run `./connect.sh fine-print --allow` instead. It ends with a real reply from the agent,
   its ID, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** you can forward the PDF the moment it arrives.
   - **Slack:** they message it or tag it in a channel. It answers only them, the person who connected it.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link chats with it in a browser, with nothing to install.
   - **Only the CatalEx app for now:** just them.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
5. **Finish** with where to reach it and something to try: "what am I agreeing to?".

## Limits to mention

- Not a lawyer, and it doesn't know every country's rules. For big or unusual agreements, see one.
- Documents you send stay in its folder on your Mac until CatalEx clears them.

## Later

Its folder is `~/catalex-agents/fine-print`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
