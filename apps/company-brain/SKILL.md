---
name: company-brain
description: Set up Company Brain and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. A company's memory: answers from chosen folders and Slack channels with source, link and date, and keeps a decision log. Use when someone wants to install, connect or change it.
---

# Set up Company Brain

A company's memory: answers from chosen folders and Slack channels with source, link and date, and keeps a decision log.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask which folder of documents to start with, and check it exists. Ask who else should be able to ask questions, and what they may see.
2. **Get a yes.** Tell them what it will be able to do: read the folders and Slack channels they choose and keep a searchable copy on this Mac. People other than them see only what they put on the shared shelf.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- company-brain --allow
   ```

   In a copy of the repository, run `./connect.sh company-brain --allow` instead. It ends with a real reply from the agent, its ID, the
   owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** they and the people or groups they pick can ask it, on their own number. One code to scan. Experimental.
   - **Web link:** anyone with the link can ask in a browser. They see only what is shared.
   - **Slack:** they can message or tag it. It answers only them, not their team.
   - **Google Chat:** the same, on Google Workspace. It answers only them.
   - **Only the CatalEx app for now:** just them.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
6. **Give them the owner code** the installer printed. They send it to the agent once, from their own direct chat and never in a group.
   For one more chat, `python3 ~/catalex-agents/company-brain/kit/clock.py owner-code` prints a new one.
7. **Slack channels, if they want them.** They run this themselves, so the key stays hidden (in Claude Code, starting with `!`):
   `python3 ~/catalex-agents/company-brain/kit/slack.py setup`. Then they type `/invite` in each channel and pick the app.
8. **Finish** with the first source. They tell the agent: "read the folder /full/path", and say whether it's private or shared. Then something to try: a question
   they know the answer to.

## Limits to mention

- It finds words, not meanings, and can't read scans, Excel, PowerPoint or photos.
- Whatever is shared can be read by everyone who can message it. With a web link, that is anyone who has the link.
- It reads the last 90 days of a Slack channel.

## Later

Its folder is `~/catalex-agents/company-brain`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
