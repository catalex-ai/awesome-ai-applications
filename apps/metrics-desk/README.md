# Metrics Desk

Ask your business's database a question in plain words and get the same exact answer every time. For owners and small teams who keep asking "how many active customers do we have?" and getting three different numbers.

You say once what a number means ("an active customer has at least one paid order in the period"). From then on every answer uses that meaning,
and says it, with the dates it covers. It can only read, and only the tables and columns you allowed. Personal columns such as names and emails stay hidden unless you show them.

## Things to say

- "active customers last month, compared with the month before"
- "split that by region"
- "show me the query"
- "send me sales and new customers for yesterday, every weekday at 9"
- "tell me when refunds this week go above 20"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/metrics-desk/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- metrics-desk
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it. At the end it shows an owner code. Send that to the agent from your own chat,
so it knows you.

Then connect the database, on the Mac:

```bash
cd ~/catalex-agents/metrics-desk
python3 source.py sqlite ~/path/to/shop.db     # a SQLite file
python3 source.py postgres                     # asks for the address and login
```

PostgreSQL needs the `psql` program (`brew install libpq`). Its login is kept in your Keychain and never appears on a command line or in the chat.
Then tell the agent "show me the tables" and choose.


## Metrics Desk or Data Analyst?

[Data Analyst](../data-analyst/README.md) is for a file: send a CSV, ask, get an answer and a chart, done. It has no memory of what your numbers
mean. Metrics Desk stays connected to a live database, keeps your definitions, controls who may see what, and sends reports and alerts by itself.

## How it was tested

Automatic tests cover the query checks, hidden columns, dates, reports, alerts and who may ask, on SQLite and on a real local PostgreSQL 16. Choosing
tables, defining a metric, comparing months and splitting by region were tried in the CatalEx app, with a made-up shop. A blocked table, a hidden email, a second
person with a code, a stranger, a report and an alert were tried with Claude Code directly. Delivery to WhatsApp, Slack and Google Chat has not been tried.

## Where it works

Best on **Slack** for you alone: it answers only the person who connected it. To let colleagues ask, use **WhatsApp** or a **web link** and give each
a one-time code ("let Sam in"). They can ask for the metrics you defined, and nothing else: no tables, no queries of their own. It also works on
every other platform in [the connection guide](../../CONNECT.md).

Your Mac needs to be on for it to answer.

## What it can touch

- Reads one database, through a connection opened read-only. Every query is checked first: one SELECT, only allowed tables and columns, only
  harmless functions.
- Keeps your definitions, reports, alerts and past queries in its own folder.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- One database at a time: SQLite, or PostgreSQL 12 or later.
- Queries stop after 15 seconds and 200 rows. Joins are written with ON, and recursive queries aren't allowed.
- Personal columns are recognised by their name and by a sample of their values. That can miss some, so read the list it shows you, and give it
  a database login that can only read what it needs.
- Dates are taken as they are stored; there is no conversion between time zones.
- Alerts are checked at the times you set, not all day, and each check or report uses a little of your Claude plan.
- Reports and alerts arrive on WhatsApp, Slack and Google Chat, not in the CatalEx app or on a web link. If the Mac was off for more than
  three hours at the time, that one is skipped.

## Make it yours

Installed, it lives in `~/catalex-agents/metrics-desk`. Edit `CLAUDE.md` there to change how it talks. Get
newer versions with `connect.sh metrics-desk --update`, which keeps a backup of your file and all your data.
