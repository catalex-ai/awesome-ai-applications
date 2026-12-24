---
name: slack-chief-of-staff
description: Set up Slack Chief of Staff and connect it to WhatsApp, Slack or Google Chat through CatalEx. Tells its owner what needs a reply on Slack, what they promised and who they're waiting for, and sends replies they approve. Use when someone wants to install, connect or change it.
---

# Set up Slack Chief of Staff

Tells its owner what needs a reply on Slack, what they promised and who they're waiting for, and sends replies they approve.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask which Slack workspace, and whether they may add apps to it. Some workspaces need an admin's approval.
2. **Get a yes.** Tell them what it will be able to do: read their Slack with a key they create, keep a list of open conversations and promises on this Mac, and post as them only after they approve the exact words. It works for them alone.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- slack-chief-of-staff --allow
   ```

   In a copy of the repository, run `./connect.sh slack-chief-of-staff --allow` instead. It ends with a real reply from the agent, its ID, the
   owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** they message their own number, and the morning brief arrives there. One code to scan. Experimental.
   - **Slack:** they message it directly. It answers only them.
   - **Google Chat:** the same, on Google Workspace.
   - **Only the CatalEx app for now:** it answers there, but a brief can't be delivered.
   - **Web link:** possible, but advise against it. It would refuse everyone who isn't the owner.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
6. **Give them the owner code** the installer printed. They send it to the agent once, from their own direct chat and never in a group.
   For one more chat, `python3 ~/catalex-agents/slack-chief-of-staff/kit/clock.py owner-code` prints a new one.
7. **Connect Slack.** They run this themselves, so the key stays hidden (in Claude Code, starting with `!`):
   `python3 ~/catalex-agents/slack-chief-of-staff/kit/slack.py setup`. It gives a link that creates the app, then asks for the User OAuth Token.
8. **Finish** with something to try: "what needs a reply?", then the channels that matter, then "send me a brief at 8:30 on weekdays".

## Limits to mention

- It sees what they see on Slack, and what it reads goes to Claude through their account. If their company has rules about that, they should check first.
- It looks when asked or at the brief time, not the moment a message arrives.
- Use a direct chat with it, never a channel.

## Later

Its folder is `~/catalex-agents/slack-chief-of-staff`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
