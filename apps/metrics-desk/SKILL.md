---
name: metrics-desk
description: Set up Metrics Desk and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Answers business questions from a SQLite or PostgreSQL database with the owner's own definitions, read-only, and sends reports and alerts. Use when someone wants to install, connect or change it.
---

# Set up Metrics Desk

Answers business questions from a database, always with the meaning its owner gave each number. Read-only.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** Tell them what it will be able to do: read the tables and columns they allow in one database, and send them
   the reports and alerts they ask for. It can never change the database.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- metrics-desk --allow
   ```

   In a copy of the repository, run `./connect.sh metrics-desk --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
3. **Give them the owner code** and tell them to send it to the agent once, from their own chat with it, not from a group.
   Whoever sends it first is the owner. For another chat later: `python3 ~/catalex-agents/metrics-desk/kit/clock.py owner-code`.
4. **Connect the database.** SQLite: ask for the file and run `python3 source.py sqlite FILE` in `~/catalex-agents/metrics-desk`.
   PostgreSQL: check that `psql` is there (`brew install libpq` if not, with their OK), advise a login that can only read, and let
   **them** run `python3 source.py postgres` in their own Terminal, because it asks for the password. Never ask for it in chat.
5. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Slack (recommended for one person):** they message it or tag it in a thread. It answers only them.
   - **WhatsApp:** their own number answers them and the people they choose. One code to scan. Experimental.
   - **Google Chat:** the same as Slack, on Google Workspace. It answers only them.
   - **Web link:** anyone with the link can open it, but only people with a one-time code get numbers.
   - **Only the CatalEx app for now:** just them. Reports and alerts can't arrive there.
6. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start, and suggest who should be able to message it.
7. **Finish** with where to reach it and something to try: "show me the tables", then "an active
   customer is someone with a paid order in the period".

## Limits to mention

- One database at a time: SQLite, or PostgreSQL 12 or later.
- Queries stop after 15 seconds and 200 rows. Joins are written with ON, and recursive queries aren't allowed.
- Personal columns are recognised by their name and by a sample of their values. That can miss some, so read the list it shows you, and give it
  a database login that can only read what it needs.
- Dates are taken as they are stored; there is no conversion between time zones.
- Alerts are checked at the times you set, not all day, and each check or report uses a little of your Claude plan.
- Reports and alerts arrive on WhatsApp, Slack and Google Chat, not in the CatalEx app or on a web link. If the Mac was off for more than
  three hours at the time, that one is skipped.

## Later

Its folder is `~/catalex-agents/metrics-desk`. Change how it talks in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking. Its data is in `data/`; leave that alone too.
