# Meeting Follow-up

Send it your notes or a transcript. It lists what was decided and who does what by when, checks the list with you, sends each person their own actions
on Slack, reminds them when something is due, and tells you what's still open.

## How it goes

1. **You send the notes:** pasted, or as a text, subtitle (`.vtt`, `.srt`) or PDF file.
2. **You check the list.** Each entry comes with a quote from the notes. Missing names and dates are pointed out, never filled in.

   > Launch review, Mon 4 Jan
   > Decisions: 1. Launch on 20 Jan
   > Actions: 2. Priya: Send the contract to Acme, due Fri 8 Jan
   > 3. NOBODY NAMED: Book the room, no date

3. **You approve the messages.** You see the exact words for each person. Nothing is sent before your yes.
4. **It follows up.** People answer "done 2" in Slack, or say what's wrong or how much longer they need.
5. **You hear what matters**, on weekday mornings and only when there's news: what got done, who needs more time, who hasn't answered.

## Things to say

- "here are the notes from today's launch review" (paste or attach them)
- "number 3 is for Sam, by Thursday"
- "what's still open?" or "what is Priya late with?"
- "what did we decide about pricing?"
- "mark 4 as done"

## Reminders

One on the day something is due, then every two days, three in all. After that it stops and tells you. An action without a date gets its first
reminder a week after you sent it. If someone says "it'll be Monday", it waits until Monday and tells you; the
date in your list changes only if you change it.

It checks once each weekday at 09:30, and whenever you ask what's open. Tell it if you want another time, or no reminders.

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/meeting-follow-up/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- meeting-follow-up
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real
reply, and gives you an owner code. Send it to the agent once, in your own chat, never in a group.

To message people on Slack, run this once and follow its three steps. Your workspace may need an admin to approve the app.

```bash
python3 ~/catalex-agents/meeting-follow-up/kit/slack.py setup
```

Without Slack it still works: it writes each person's message for you to pass on, and tells you when something is due.

**Where it works:** talk to it on Slack, WhatsApp, Google Chat or in the CatalEx app. It works only for you, the owner. For the morning news to arrive by itself,
connect one of the first three; CatalEx can't deliver scheduled messages to its own app. Your colleagues answer the small Slack app's messages; they
can't chat with the agent.

## What it can touch

- Reads files you attach in the chat.
- Your Slack app can message people, read its own direct messages and list people. It can't read your channels. Its key is in your
  Mac's Keychain.
- Decisions, actions, quotes and replies are in one file on your Mac, in `~/catalex-agents/meeting-follow-up/data`. The full notes aren't copied there.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries your chats with it.

A reply can close only the actions of the person who wrote it. Your yes to a set of messages also covers the reminders for them, which you see at the same time.

## How it stays honest

For pasted notes and text files, code checks that every quote is in the notes word for word, and that numbers and links in an entry are too. For a PDF or a very
long paste it can't, and says so. A plain "done", "done 4" or "all done" is handled by code. If "done" could mean two things, the agent reads it, and
asks you when it isn't clear.

## Limits

- Your Mac has to be on at the check. It still runs up to three hours late; otherwise the next day's check catches up.
- It can miss something or misread who said what, above all in automatic transcripts without speaker names. That's why you check the list.
- It doesn't record or join meetings, and it can't open Word files or audio. Paste the text instead.
- Two people with the same name: it asks which one you mean.
- Changing an action after it was sent doesn't tell the person until you approve a new message.
- Tried with Claude Code directly and a stand-in for Slack: pasted notes, a transcript, a PDF, sending, replies and the daily check. It hasn't
  been tried in the CatalEx app yet, and delivery through real Slack and WhatsApp hasn't been tested yet.

## Make it yours

Installed, it lives in `~/catalex-agents/meeting-follow-up`. Edit `CLAUDE.md` there to change how it reads notes. Get newer versions
with `connect.sh meeting-follow-up --update`, which keeps a backup of your file. Before you delete it, run
`python3 ~/catalex-agents/meeting-follow-up/kit/slack.py forget` to remove the Slack key.
