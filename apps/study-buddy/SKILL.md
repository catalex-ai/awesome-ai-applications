---
name: study-buddy
description: Set up Study Buddy and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Teaches from your own notes, quizzes you and comes back to what you got wrong. Use when someone wants to install, connect or change it.
---

# Set up Study Buddy

Teaches from your own notes, quizzes you and comes back to what you got wrong.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read the notes you give it, search the web, and keep each person's progress in its own folder.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- study-buddy --allow
   ```

   In a copy of the repository, run `./connect.sh study-buddy --allow` instead. It ends with a real reply from the agent,
   its ID, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** five questions while you wait for the bus add up.
   - **Slack:** they message it or tag it in a channel. It answers only them, the person who connected it.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link chats with it in a browser, with nothing to install.
   - **Only the CatalEx app for now:** just them.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
5. **Finish** with where to reach it and something to try: "quiz me on chapter 4".

## Limits to mention

- It can be wrong; your course material wins.
- It teaches homework rather than doing it.
- Everyone who can message it can learn from what's in `materials`.
- Each person gets their own notes, and it's told never to share them. That's an instruction, not a lock: connect it for people you trust.

## Later

Its folder is `~/catalex-agents/study-buddy`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
