---
name: group-memory
description: Set up Group Memory and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. The member of your WhatsApp group who remembers everything: plans, decisions, who said they'd do what, shared lists and dates. Use when someone wants to install, connect or change it.
---

# Set up Group Memory

The member of your WhatsApp group who remembers everything: plans, decisions, who said they'd do what, shared lists and dates.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: keep each group's plans, decisions, tasks, lists and dates apart from every other group's, and send a group the reminders it asks for.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- group-memory --allow
   ```

   In a copy of the repository, run `./connect.sh group-memory --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **The owner code.** The owner code isn't needed for this app: nothing in it is only for the owner.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** your own number, in the groups you choose. One code to scan. Experimental.
   - **Web link:** each visitor gets a private memory. No groups.
   - **Slack or Google Chat:** answers only them, so not for a group.
   - **Only the CatalEx app for now:** just them, as a private memory.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it. Allow only the groups they name, and suggest they tell each group that it is there.
6. **Finish** with where to reach it and something to try: "mention their own number in the group with: what did I miss?".

## Limits to mention

- WhatsApp Personal is experimental and isn't an official WhatsApp integration. WhatsApp may limit a number that uses one.
- The AI decides what was a decision and what was a joke. Correct it in the chat when it's wrong.
- It answers as your number, so tell the group it is there.
- If the Mac is asleep, a reminder is sent up to 3 hours late, then marked as missed.

## Later

Its folder is `~/catalex-agents/group-memory`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
