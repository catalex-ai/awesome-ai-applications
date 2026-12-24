---
name: calendar-manager
description: Set up Calendar Manager and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Your Google Calendar by chat: see your week, find time, and add, move or cancel events after you've said yes to the exact change. Use when someone wants to install, connect or change it.
---

# Set up Calendar Manager

Your Google Calendar by chat: see your week, find time, and add, move or cancel events after you've said yes to the exact change.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: see and change events on your own Google calendars, after you say yes to each change, and offer other people free times without showing them your events if you turn that on.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- calendar-manager --allow
   ```

   In a copy of the repository, run `./connect.sh calendar-manager --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Connect Google**. Follow "Connect your calendar" in
   https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/calendar-manager/README.md, one step at a time.
   They make the key and sign in themselves. Never ask for the key or a code in chat.
4. **The owner code.** Send the owner code from the installer to the agent, once, in a private chat. Never in a group.
5. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** they use it from their own chat, and the people they choose can ask for a time. One code to scan. Experimental.
   - **Web link:** anyone with the link can ask for a time, if they turn that on.
   - **Slack or Google Chat:** answers only them.
   - **Only the CatalEx app for now:** just them. Messages it starts by itself don't arrive there.
6. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it. Offering times to others starts off. Turn it on only if they ask.
7. **Finish** with where to reach it and something to try: "how does next week look?".

## Limits to mention

- It uses your main calendar only. Events in other calendars don't count as busy.
- It can't change an event someone else organises. Answer those in Google Calendar.
- For a repeating event it changes one time, or the time of day of all of them. Not "this and all later ones".
- Whoever is in a chat you confirm with the owner code can use it as you. Don't send the code in a group.
- The code can't read your yes itself. It relies on the AI to wait for one, and makes it hard to skip.
- Free times show when you're busy, though never why.

## Later

Its folder is `~/catalex-agents/calendar-manager`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
