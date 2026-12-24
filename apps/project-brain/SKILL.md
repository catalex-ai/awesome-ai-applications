---
name: project-brain
description: Set up Project Brain and connect it to Slack, WhatsApp, Google Chat or a web link through CatalEx. Reads a git repository, keeps up with new commits, answers questions with file, line and commit, and keeps notes that are marked out of date when the code changes. Use when someone wants to install, connect or change it.
---

# Set up Project Brain

Knows your code repository: answers with file and line, remembers decisions, and tells you what changed and why.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask which git repository it should work on, and check the folder exists.
2. **Get a yes.** Tell them what it will be able to do: read the repository they choose through its own copy, fetch new commits with the access git already has on this Mac, keep notes, and send updates they ask for. It can't change or run code.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- project-brain --repo ~/code/my-project --allow
   ```

   In a copy of the repository, run `./connect.sh project-brain --repo ~/code/my-project --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Slack (recommended):** they message it or tag it in a thread. It answers only the person who connected it.
   - **WhatsApp:** they message their own number and it answers there. One code to scan. Experimental.
   - **Google Chat:** the same as Slack, on Google Workspace. It answers only the person who connected it.
   - **Web link:** a chat in a browser. Others who open it get no answers without an owner code.
   - **Only the CatalEx app for now:** just them. Messages at set times do not arrive there.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start.
6. **Give them the owner code.** They send it to the agent once, from the chat they will use. It works one time. For another chat,
   `python3 kit/clock.py owner-code` in its folder prints a new one. In a group or thread, everyone there could then use the agent.
7. **Finish** with where to reach it and something to try: "where should I start reading?".

## Limits to mention

- It finds code by words and exact text, not by meaning, so it can need a second try with other names.
- "Why" comes from commit messages. If they give no reason, it says so.
- First setup of a large project takes a while: about 7,000 files took around 15 seconds of work here.
- One repository for each installed copy. For another, install again with `--to` and a different folder.

## Later

Its folder is `~/catalex-agents/project-brain`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
