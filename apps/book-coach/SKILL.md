---
name: book-coach
description: Set up Book Coach and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Helps you write your book: remembers the story, unsticks scenes, gives honest notes in your voice. Use when someone wants to install, connect or change it.
---

# Set up Book Coach

Helps you write your book: remembers the story, unsticks scenes, gives honest notes in your voice.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read what you send it, search the web, and keep notes on each person's book in its own folder.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- book-coach --allow
   ```

   In a copy of the repository, run `./connect.sh book-coach --allow` instead. It ends with a real reply from the agent,
   its ID, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** ideas come away from the desk, and it's a voice note or text away.
   - **Slack:** they message it or tag it in a channel. It answers only them, the person who connected it.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link chats with it in a browser, with nothing to install.
   - **Only the CatalEx app for now:** just them.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
5. **Finish** with where to reach it and something to try: "here's chapter 3, be honest".

## Limits to mention

- It coaches; it doesn't ghost-write the whole book.
- Keep your manuscript in your own files. Its notes aren't a backup.
- Each person gets their own notes, and it's told never to share them. That's an instruction, not a lock: connect it for people you trust.

## Later

Its folder is `~/catalex-agents/book-coach`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
