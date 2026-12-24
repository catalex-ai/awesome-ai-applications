# Standup Collector

Runs your team's stand-up in writing. At the time you choose it asks each person on Slack, reminds once whoever hasn't
answered, and posts one summary in your channel: what's in the way first, then who did what, then who hasn't replied.

## A day with it

> **09:30, to each person:** Hi Priya, it's time for the Web team stand-up. Please reply here by 11:00 London time: ...
> Last time you said this was in your way: "the API key". Is it sorted?
>
> **10:15:** one reminder, only to people who haven't answered.
>
> **11:00, in #web-standup:**
> *Web team stand-up, Mon 4 Jan*
> *In the way*
> • Sam: waiting for the design (since Fri 1 Jan)
> *Updates*
> • Priya: Done: the login page. Next: search.
> • Sam: Next: checkout, once the design is in.
> *No reply yet:* Lee

If someone was missing, it looks once more two hours later and adds late or edited replies under the summary. It asks about open
blockers again the next working day, until the person says they're sorted.

## Things to say

- "set up a stand-up for Priya, Sam and Lee, weekdays at 9:30, summary in #web-standup"
- "who hasn't answered yet?"
- "what did Priya do last week?"
- "Friday is a holiday" or "Lee is away until the 12th"
- "ask only two questions: what's next, and what's in your way"
- "show me the summary before you post it"

## Three ways to use it

| Your team is on | How it works | What you need |
| --- | --- | --- |
| **Slack** | It messages each person and posts the summary in a channel | A small Slack app of your own, made once from a link |
| **A WhatsApp group** | It asks in the group. People tag it or reply to it, and the summary goes there | WhatsApp connected in CatalEx, with that group allowed |
| **A Slack thread** | People write in a thread. You tag it there and it sums up | Slack connected in CatalEx |

For a group or thread, it gives you a 6-digit code to send there once (a group) or in each thread (threads). Without the code
it can still sum up a thread, but doesn't keep it.

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/standup-collector/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- standup-collector
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real
reply, and gives you an owner code to send to the agent once. Send it in your own chat, never in a group: whoever is in that
chat becomes the owner.

To message your team on Slack, run this once and follow its three steps:

```bash
python3 ~/catalex-agents/standup-collector/kit/slack.py setup
```

Then invite the app to the summary channel with `/invite`. Your workspace may need an admin to approve the app.

**Where you talk to it:** connect it to Slack, WhatsApp or Google Chat, so it can tell you when something goes wrong. CatalEx can't
deliver scheduled messages to its own app. The team's questions and summary still go out through your Slack app if you only
use the CatalEx app, but you'd have to ask how it went.

On Slack and Google Chat, CatalEx answers only the person who connected it. Your team answers the
small Slack app's messages; they can't chat with the agent there.

## What it can touch

- Your Slack app can message people, read its own direct messages, list people and channels, and post where it is invited. It
  can't read your channels or anyone's other messages. Its key is in your Mac's Keychain.
- Settings, replies and history are in one file on your Mac, in `~/catalex-agents/standup-collector/data`.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries your chats with it.

You see the exact questions and reminder before anything is sent, and nothing starts until you say yes. That yes also covers
posting each day's summary; choose "show me first" to approve each one. Every message tells people where their reply goes.

## How it runs by itself

Asking, reminding, reading replies, layout and history are plain code. The agent only shortens what each person wrote, and the code
refuses a line with a number or link that isn't in their reply, or a summary that leaves someone out.

The scheduler can wake an agent but can't run an app's own code, so each step is a short agent turn: normally three a
day for each team, and a fourth if someone was late. Slack keeps the replies, so it reads them at the reminder, at the cut-off and when you ask, instead of
checking all day. Each message is written down before it is sent, and after a restart it looks in Slack before sending again.

## Limits

- Your Mac has to be on at those times. If it wakes up to three hours late, the stand-up starts late and everyone gets the full time.
  Later than that, the day is skipped and you're told.
- One time zone for each team, and up to 40 people.
- Someone in two stand-ups should answer in the thread under each question. Otherwise the reply counts for the newest one.
- It reads text. For a file or voice note it only says that one was sent.
- If Slack doesn't confirm a summary, it asks you to look instead of risking a second post.
- In a WhatsApp group, it trusts the name shown in the chat, and everyone in the group can see its history there.
- The short lines are written by AI. The full replies stay in the history; ask to see one.
- Tried with a stand-in for Slack: in the CatalEx app (setup, a day's stand-up, late replies, a group) and with Claude Code directly (the next
  day's blockers, a thread). Delivery through real Slack and WhatsApp hasn't been tested yet.

## Make it yours

Installed, it lives in `~/catalex-agents/standup-collector`. Edit `CLAUDE.md` there to change how it writes. Get newer versions
with `connect.sh standup-collector --update`, which keeps a backup of your file. To delete a team's history, ask it to remove the
stand-up. Before you delete the agent, run `python3 ~/catalex-agents/standup-collector/kit/slack.py forget` to remove the Slack key.
