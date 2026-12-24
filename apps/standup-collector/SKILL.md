---
name: standup-collector
description: Set up Standup Collector and connect it to Slack, WhatsApp or Google Chat through CatalEx. It asks each person on a team for their stand-up, reminds once, and posts one summary with blockers first. Use when someone wants to install, connect or change it.
---

# Set up Standup Collector

Asks each person on a team for their stand-up on Slack, reminds once, and posts one summary with blockers first.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Ask where the team is:** Slack, a WhatsApp group, or a Slack thread they already use for stand-ups.
2. **Get a yes.** Tell them what it will be able to do: message the people they name through their own Slack app, read the replies to
   it, post in the channel they choose, and keep the history on this Mac. Everything else is refused. It runs on this Mac, and CatalEx
   Cloud carries their chats with it.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- standup-collector --allow
   ```

   In a copy of the repository, run `./connect.sh standup-collector --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply and the code. They send
   the code to the agent once, in their own chat with it, never in a group.
4. **Ask: "Do you want to connect it to a platform?"** This is where they talk to it. List them all, best one first:
   - **Slack (recommended):** they message it or tag it in a thread. It answers only them.
   - **WhatsApp:** their own number answers them and the groups they choose. One code to scan. Experimental. Pick this for a stand-up in a group.
   - **Google Chat:** like Slack, on Google Workspace. It answers only them.
   - **Web link:** not a good fit. Anyone with the link can chat with it, and scheduled messages don't arrive there.
   - **Only the CatalEx app for now:** just them. Slack stand-ups still run, but it can't report to them by itself.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start.
6. **For stand-ups by Slack message**, the team is reached through a small Slack app of their own, separate from step 5. It asks for a secret, so they run it
   themselves in their own window (in Claude Code, starting with `!`):

   ```bash
   python3 ~/catalex-agents/standup-collector/kit/slack.py setup
   ```

   Then they invite that app to the summary channel with `/invite`. A workspace admin may have to approve it. Never ask for the token in chat.
7. **Finish** with where to reach it and something to try: "set up a stand-up for Priya and Sam, weekdays at 9:30, summary in
   #web-standup". Nobody is messaged until they've seen the exact words and said yes.

## Limits to mention

- The Mac has to be on at stand-up time.
- Colleagues on Slack answer the small app's messages; they can't chat with the agent.
- One time zone for each team.

## Later

Its folder is `~/catalex-agents/standup-collector`. Change how it writes in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
