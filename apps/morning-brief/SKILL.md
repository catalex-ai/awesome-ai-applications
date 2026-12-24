---
name: morning-brief
description: Set up Morning Brief and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. One short message every morning with your day in it: calendar, weather, things to do, birthdays and the news you care about. Use when someone wants to install, connect or change it.
---

# Set up Morning Brief

One short message every morning with your day in it: calendar, weather, things to do, birthdays and the news you care about.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read the calendar links, news feeds and weather each person chooses, keep their tasks and birthdays apart from everyone else's, and send them a message each morning.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- morning-brief --allow
   ```

   In a copy of the repository, run `./connect.sh morning-brief --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Connect Google** if they want its calendar or email in the brief. A calendar link needs none of this. Follow "What it can use" in
   https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/morning-brief/README.md, one step at a time.
   They make the key and sign in themselves. Never ask for the key or a code in chat.
4. **The owner code.** Only needed for Google calendar and email: then they send the owner code from the installer once, in a private chat.
5. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** a message on their phone each morning, and for the people they choose. One code to scan. Experimental.
   - **Slack or Google Chat:** answers only them, and the brief arrives there.
   - **Web link:** people can ask for a brief, but it can't be sent to them each morning.
   - **Only the CatalEx app for now:** they can ask for it, but it won't arrive by itself.
6. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it. Ask who else should have their own brief.
7. **Finish** with where to reach it and something to try: "I live in Pune, send it at 7:15".

## Limits to mention

- The AI writes the message from the facts it is given and is told to add nothing. Follow the link before you rely on a story.
- News searches are in English, and are for personal, non-commercial use under Bing's terms. So is Open-Meteo's free service.
- Some unusual repeating events can't be read. It says how many it left out.
- A shared calendar link can lag: Google may take hours to update it.
- One time for the morning message, on the days you pick.
- The Mac has to be awake. A message is sent up to 3 hours late, then skipped.

## Later

Its folder is `~/catalex-agents/morning-brief`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
