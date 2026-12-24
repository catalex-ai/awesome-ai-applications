---
name: approval-desk
description: Set up Approval Desk and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Handles leave, expense and purchase requests: collects what is missing, checks the rules, asks the right approver and keeps a log. Use when someone wants to install, connect or change it.
---

# Set up Approval Desk

Takes requests such as leave, expenses and purchases, gets a decision from the right person, and keeps the log.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: keep requests, decisions and a log in its own folder, and message the
   people on their list about their own requests, in wording they approve first.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- approval-desk --allow
   ```

   In a copy of the repository, run `./connect.sh approval-desk --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Give them the owner code** and tell them to send it to the agent once, from their own chat with it, not from a group.
   Whoever sends it first is the owner. For another chat later: `python3 ~/catalex-agents/approval-desk/kit/clock.py owner-code`.
4. **Help them plan it**, for them to tell the agent in chat: the currency, who is in which team, who approves for whom, and the rules for each
   kind of request. Explain the codes: each person gets one from the owner and sends it from their own direct chat; the owner then
   confirms approvers' chats, never a group.
5. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** their own number answers the team members they choose. One code to scan. Experimental.
   - **Web link:** anyone with the link can open it, but only people with a code can use it. It can't write to them first.
   - **Slack:** on Slack, a CatalEx agent answers only the person who connected it. For the whole team, also let **them** run
     `python3 kit/slack.py setup` in `~/catalex-agents/approval-desk` in their own Terminal (it asks for a secret), then have them tell the
     agent whose Slack account is whose and to check Slack every hour.
   - **Google Chat:** answers only the person who connected it, so it suits the owner, not the team.
   - **Only the CatalEx app for now:** just them, to try it.
6. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
7. **Finish** with where to reach it and something to try: "add Sam, team Shop, approver Lee".

## Limits to mention

- Each person needs a code sent once from their own chat, or a linked Slack account. Someone who isn't on the list can't ask for anything.
- CatalEx tells the agent which chat a message comes from, not whether a person or a group is in it. That is why you confirm each approver's chat. If you
  confirm a group, everybody in it can decide. Someone holding an approver's unlocked phone can too.
- A decision is final. The person can cancel and ask again.
- The log can't be changed by the agent or by anyone in a chat. Someone with full access to the Mac's files could still rebuild it, so export it now and then and
  keep the copy, with its last seal, somewhere else.
- It doesn't store receipt pictures, only a receipt number or link. One currency. Working days are Monday to Friday, without public holidays.
- People on a web link or in the CatalEx app can't be written to first. They see the answer when they ask.
- CatalEx lets an agent start about 20 messages an hour and 100 a day, so a busy hour is spread out. On Slack, answers are read once an hour, not at once.

## Later

Its folder is `~/catalex-agents/approval-desk`. Change how it talks in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking. Its data is in `data/`; leave that alone too.
