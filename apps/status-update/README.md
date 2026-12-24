# Status Update

Keeps track of your projects from the messages people send, and writes the weekly update for your team, leadership or
customers: what changed since the last one, what's at risk, and what nobody has said anything about.

## What you get

> *Project update, Fri 8 Jan*
> *Changed since Fri 1 Jan*
> • Payroll: off track (was at risk). The bank rejected the test file. Next: new file, by Tue 12 Jan (was Tue 5 Jan). Lee.
> • Checkout: on track. 3 bugs left. Next: launch, by Wed 20 Jan. Priya.
> *No news*
> • Search: at risk. Next: pick a supplier. Sam. (no update since Mon 28 Dec)

Statuses, dates, "was" and the warnings come from the notes by code. The AI writes only the short line for each project, and a number or
link that isn't in the notes is refused.

## Things to say

- "Checkout is at risk, legal needs another week. Now 20 January"
- "where does everything stand?"
- "every Friday at 3, write the update for leadership, and ask project owners on Thursday morning"
- "ask Priya where Checkout is"
- "write the update for customers"
- "what happened with Payroll in December?"

## Who gets what

| For | They see |
| --- | --- |
| **Team** | Every project, with owner, next step, date and warnings |
| **Leadership** | Trouble first. Projects that are fine and unchanged share one line |
| **Customers** | Only projects you gave a customer name, in plain words. No owners, no internal names, no statuses |

Each audience has its own "since the last one", counted from the last update you sent them. A finished project is reported once.

## The week, if you want it

It asks each project owner on Slack before the day, with what it has now, so they only need to correct it. It reminds them once. When the update is
due, it saves their replies and shows you the draft. **It never posts an update by itself**: say "post 7" and it goes to the channel,
or copy the text and say "mark 7 as sent".

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/status-update/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- status-update
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real
reply, and gives you an owner code. Send it to the agent once, in your own chat, never in a group.

It works without Slack: you tell it the news. To ask project owners and post updates there, run this once and follow its three steps, then
invite the app to your channel with `/invite`:

```bash
python3 ~/catalex-agents/status-update/kit/slack.py setup
```

**Where it works:** talk to it on Slack, WhatsApp, Google Chat or in the CatalEx app. For the weekly draft to arrive by itself,
connect one of the first three; CatalEx can't deliver scheduled messages to its own app. On Slack and Google Chat only the person who connected it
gets an answer, so colleagues send news by replying to your Slack app's message. On WhatsApp you can let in a colleague, who then sees only their own projects, or a group. The code for that works once, for
whoever sends it first, so pass it on privately.

## What it can touch

- Your Slack app can message people, read its own direct messages, list people and channels, and post where it is invited. It can't
  read your channels. Its key is in your Mac's Keychain.
- Projects, notes and past updates are in one file on your Mac, in `~/catalex-agents/status-update/data`.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries your chats with it.

A Slack reply can change only the projects of the person who wrote it. Strangers see nothing. Your yes to the weekly plan
covers its questions and reminder; every other message to people needs its own yes.

## Limits

- Your Mac has to be on when it asks and writes. It still runs up to three hours late.
- One weekly plan. Ask for other audiences whenever you want.
- A project is marked after 7 days without news. One owner for each project.
- It reads the words in a message, not tickets, boards or files.
- The check catches invented numbers and links, not every wrong word. Read the draft before you send it.
- It asks and writes in short agent turns, normally three a week, because the scheduler can't run an app's own code.
- Tried with a stand-in for Slack: in the CatalEx app (saving news, a draft, asking project owners) and with Claude Code directly (the whole
  week, posting, a customer update, letting in a colleague). Delivery through real Slack and WhatsApp hasn't been tested yet.

## Make it yours

Installed, it lives in `~/catalex-agents/status-update`. Edit `CLAUDE.md` there to change how it writes. Get newer versions
with `connect.sh status-update --update`, which keeps a backup of your file. Before you delete it, run
`python3 ~/catalex-agents/status-update/kit/slack.py forget` to remove the Slack key.
