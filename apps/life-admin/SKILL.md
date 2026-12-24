---
name: life-admin
description: Set up Life Admin and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Remembers what runs out, what renews and what needs a service, and reminds you in good time. Use when someone wants to install, connect or change it.
---

# Set up Life Admin

Remembers what runs out, what renews and what needs a service, and reminds you in good time.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read photos and PDFs you send it, keep dates, costs and at most the last 4 characters of any ID number, apart for each person, and send reminders.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- life-admin --allow
   ```

   In a copy of the repository, run `./connect.sh life-admin --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **The owner code.** The owner code isn't needed for this app: nothing in it is only for the owner.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** they can photograph a letter and send it. One code to scan. Experimental.
   - **Slack or Google Chat:** answers only them, and reminders arrive there.
   - **Web link:** each visitor has their own list, but reminders can't reach them.
   - **Only the CatalEx app for now:** just them. Reminders don't arrive there.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it. Everyone they allow gets a separate list.
6. **Finish** with where to reach it and something to try: "my passport expires on 3 May 2031".

## Limits to mention

- The photo itself, and anything you type, stays in the chat and in CatalEx's history. Delete it there if it shows an ID.
- The number cutting works on patterns, so phone numbers are cut too, and a very short ID number could get through.
- Yearly costs are what you told it, projected over a year. It isn't connected to a bank or to email.
- From a long PDF it sees pictures of the first 4 pages, and the text of the rest if the file has any.
- It never cancels, pays or renews anything, and it isn't legal or tax advice.
- If the Mac is off when a reminder is due for more than 3 hours, that one is missed. Asking "what's coming up?" shows it.

## Later

Its folder is `~/catalex-agents/life-admin`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
