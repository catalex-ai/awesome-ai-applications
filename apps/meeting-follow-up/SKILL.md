---
name: meeting-follow-up
description: Set up Meeting Follow-up and connect it to Slack, WhatsApp or Google Chat through CatalEx. It turns meeting notes or a transcript into decisions and actions, sends people their actions after a yes, and chases what is due. Use when someone wants to install, connect or change it.
---

# Set up Meeting Follow-up

Turns meeting notes or a transcript into decisions and actions, sends people their actions after a yes, and chases what is due.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read the notes they send, keep decisions and actions on this Mac and, if they
   connect their own Slack app, send people the messages they approve and read the replies. Everything else is refused. It runs on this
   Mac, and CatalEx Cloud carries their chats with it.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- meeting-follow-up --allow
   ```

   In a copy of the repository, run `./connect.sh meeting-follow-up --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply and the code. They send
   the code to the agent once, in their own chat with it, never in a group.
3. **Ask: "Do you want to connect it to a platform?"** This is where they talk to it. List them all, best one first:
   - **Slack (recommended):** they message it, or tag it in the thread where the notes are. It answers only them.
   - **WhatsApp:** their own number answers them. One code to scan. Experimental.
   - **Google Chat:** like Slack, on Google Workspace. It answers only them.
   - **Web link:** not a good fit. It works only for its owner.
   - **Only the CatalEx app for now:** just them. The morning news can't arrive by itself; they ask what's open.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start.
5. **Offer to connect people on Slack.** Messages to colleagues go through a small Slack app of their own, separate from step 3. It asks for a
   secret, so they run it themselves in their own window (in Claude Code, starting with `!`):

   ```bash
   python3 ~/catalex-agents/meeting-follow-up/kit/slack.py setup
   ```

   A workspace admin may have to approve it. Never ask for the token in chat. Without it, the agent writes messages for them to pass on.
6. **Finish** with where to reach it and something to try: paste the notes of their last meeting. Nobody is messaged until they've seen the exact words and said yes.

## Limits to mention

- The Mac has to be on for reminders.
- It can misread notes, so they check the list first.
- Colleagues on Slack answer the small app's messages; they can't chat with the agent.

## Later

Its folder is `~/catalex-agents/meeting-follow-up`. Change how it reads notes in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
