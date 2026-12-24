---
name: trip-planner
description: Set up Trip Planner and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Plans a trip with you or your group chat: days that fit together, real opening hours, a running plan. Use when someone wants to install, connect or change it.
---

# Set up Trip Planner

Plans a trip with you or your group chat: days that fit together, real opening hours, a running plan.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: search the web and keep notes about each person's trips in its own folder.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- trip-planner --allow
   ```

   In a copy of the repository, run `./connect.sh trip-planner --allow` instead. It ends with a real reply from the agent,
   its ID, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** trips get planned in WhatsApp, and you can ask it things on the road.
   - **Slack:** they message it or tag it in a channel. It answers only them, the person who connected it.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link chats with it in a browser, with nothing to install.
   - **Only the CatalEx app for now:** just them.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
5. **Finish** with where to reach it and something to try: "5 days in Vietnam in March, two adults and a toddler, mid budget".

## Limits to mention

- It doesn't book or pay. It gives you the link.
- Prices and hours change; it tells you when and where it checked.
- Each person gets their own notes, and it's told never to share them. That's an instruction, not a lock: connect it for people you trust.

## Later

Its folder is `~/catalex-agents/trip-planner`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
