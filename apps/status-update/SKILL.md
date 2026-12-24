---
name: status-update
description: Set up Status Update and connect it to Slack, WhatsApp or Google Chat through CatalEx. It keeps project statuses from messages, asks project owners for news, and writes a weekly update showing what changed. Use when someone wants to install, connect or change it.
---

# Set up Status Update

Keeps project statuses from messages, asks project owners for news, and writes a weekly update showing what changed.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: keep project statuses on this Mac and, if they connect their own Slack app,
   message project owners and post updates they approve. Everything else is refused. It runs on this Mac, and CatalEx Cloud carries
   their chats with it.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- status-update --allow
   ```

   In a copy of the repository, run `./connect.sh status-update --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply and the code. They send
   the code to the agent once, in their own chat with it, never in a group.
3. **Ask: "Do you want to connect it to a platform?"** This is where they talk to it. List them all, best one first:
   - **Slack (recommended):** they message it or tag it in a thread. It answers only them.
   - **WhatsApp:** their own number answers them, and the people and groups they choose. One code to scan. Experimental. Pick this if
     colleagues should send news in a group.
   - **Google Chat:** like Slack, on Google Workspace. It answers only them.
   - **Web link:** not a good fit. Scheduled messages don't arrive there.
   - **Only the CatalEx app for now:** just them. The weekly draft can't arrive by itself; they ask for it.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start.
5. **Offer the team's side of Slack:** asking project owners and posting updates goes through a small Slack app of their own, separate from step 4.
   It asks for a secret, so they run it themselves in their own window (in Claude Code, starting with `!`):

   ```bash
   python3 ~/catalex-agents/status-update/kit/slack.py setup
   ```

   Then they invite that app to the channel for updates with `/invite`. A workspace admin may have to approve it. Never ask for the token in chat.
6. **Finish** with where to reach it and something to try: "Checkout is at risk, legal needs another week. Priya owns it."

## Limits to mention

- The Mac has to be on when it asks and writes.
- It never posts an update without their yes.
- Colleagues on Slack answer the small app's messages; they can't chat with the agent.

## Later

Its folder is `~/catalex-agents/status-update`. Change how it writes in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
