---
name: office-twin
description: Set up Office Twin and connect it to WhatsApp, a web link, Slack or Google Chat through CatalEx. Answers colleagues for its owner from facts the owner approved, and asks the owner about everything else. Use when someone wants to install, connect or change it.
---

# Set up Office Twin

Answers colleagues for its owner from facts the owner approved, and asks the owner about everything else.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask who will write to it and what they usually ask. If they want something that speaks as them, about their life, that is `digital-twin` instead.
2. **Get a yes.** Tell them what it will be able to do: tell people who message it only the facts they approved for them, and hold every other question. It sends a held answer only after they approve the exact words. If they connect Slack, it reads their direct messages there and mentions of them.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- office-twin --allow
   ```

   In a copy of the repository, run `./connect.sh office-twin --allow` instead. It ends with a real reply from the agent, its ID, the
   owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** the people and groups they pick write to their number and it answers. One code to scan. Experimental.
   - **Web link:** colleagues chat with it in a browser. Anyone with the link can.
   - **Slack:** for their own chat with it. It answers only them there; colleagues on Slack are step 7.
   - **Google Chat:** the same, on Google Workspace. It answers only them.
   - **Only the CatalEx app for now:** just them, to try it.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
6. **Give them the owner code** the installer printed. They send it to the agent once, from their own direct chat and never in a group.
   For one more chat, `python3 ~/catalex-agents/office-twin/kit/clock.py owner-code` prints a new one.
7. **Colleagues on Slack, if they want that.** They run this themselves, so the keys stay hidden (in Claude Code, starting with `!`):
   `python3 ~/catalex-agents/office-twin/kit/slack.py setup`. Then they type `/invite` in the channels where mentions should count. Replies come from the app, not from them.
8. **Finish** with the first facts. They tell the agent their name, then "tell everyone that...". To see what a colleague sees, open a second chat that hasn't sent the owner code.

## Limits to mention

- Anything about money, commitments, personal or sensitive topics always comes to them. Those words are recognised in English.
- Someone on a web link has to come back to the chat to see an approved answer.
- It looks at Slack when asked or at set times, not instantly.

## Later

Its folder is `~/catalex-agents/office-twin`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
