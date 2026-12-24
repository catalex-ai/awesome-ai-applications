---
name: event-host
description: Set up Event Host and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Runs an event's guest side: details, RSVPs with plus-ones and food needs, questions, a waiting list, reminders and a headcount. Use when someone wants to install, connect or change it.
---

# Set up Event Host

Looks after an event's guests: invitation, RSVPs, questions, waiting list, reminders and a live headcount.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: keep their event and guest list in its own folder, answer guests from
   what they told it, and send guests only messages they approved.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- event-host --allow
   ```

   In a copy of the repository, run `./connect.sh event-host --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Give them the owner code** and tell them to send it to the agent once, from their own chat with it, not from a group.
   Whoever sends it first is the owner. For another chat later: `python3 ~/catalex-agents/event-host/kit/clock.py owner-code`.
4. **Collect the event with them**, for them to tell the agent in chat: title, date and time, place, how many people in all, plus-ones, and what guests will ask
   about, such as parking, dress and children.
5. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** their own number answers the guests they choose. One code to scan. Experimental.
   - **Web link:** anyone with the link can answer in a browser, with nothing to install. Good for a large invitation. It can't write to
     them first, so reminders don't reach them. Suggest a daily limit.
   - **Slack or Google Chat:** it answers only the person who connected it, so guests can't use it there. Fine for the host's own chat.
   - **Only the CatalEx app for now:** just them, to try it.
6. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
7. **Finish** with where to reach it and something to try: "I'm hosting a dinner on 6 March at
   7, for 12 people".

## Limits to mention

- One chat is one identity. In a group or family chat, everyone there can see and change the answers given in it.
- A web link is open to anyone who has it. Someone could answer under several names; you see every answer and can remove one. Invitation words keep events apart, and
  you can require them.
- It can't write first to people on a web link or in the CatalEx app. They see news when they come back. It lists guests a message didn't reach.
- CatalEx lets an agent start about 20 messages an hour and 100 a day. A message to 60 guests takes about three hours, so plan reminders early, or raise the limits in CatalEx
  and tell the agent.
- If the Mac is off for more than three hours at reminder time, the reminder doesn't go by itself. The headcount says so, and you can still send it.
- When a place opens, it goes to the next guest who fits. If they can't be reached, they still hold it until you change that.

## Later

Its folder is `~/catalex-agents/event-host`. Change how it talks in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking. Its data is in `data/`; leave that alone too.
