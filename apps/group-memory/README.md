# Group Memory

The member of your WhatsApp group who remembers everything: plans, decisions, who said they'd do what, shared lists and dates.

Ask "what did I miss?" and it reads back through the group and tells you what changed: decisions first, then dates,
then anything waiting for you. It keeps what matters, so "who's booking the house?" has an answer weeks later, and it
reminds the whole group. Each group has its own memory, and anyone in the group can have something forgotten.

## Things to say

- "what did I miss?"
- "who said they'd bring the tent?"
- "add ice and sunscreen to the shopping list"
- "remind us on Sunday at 10 to book the house"
- "send us a round-up every Monday at 8"
- "forget what I said about work"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/group-memory/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- group-memory
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## How it sees the group

- People mention or reply to your number and it answers. Other messages don't wake it, but CatalEx keeps them in a numbered
  record, which it reads the next time someone does. It notes how far it got, so nothing is read past.
- It can't see anything from before you allowed the group, or messages older than your CatalEx retention setting.
- A scheduled round-up can't open that record. It uses what was saved the last time someone woke the agent, and says up to when.
- A group looks like one person to its tools, so everyone in it can see, change and erase what is saved there.

## Where it works

Made for a group on **WhatsApp Personal**, your own number linked to CatalEx. You choose which groups it may answer in.
CatalEx's record of the group is only available there. In a one-to-one chat, on a web link or in the CatalEx app it works as a private memory of what you tell it.
On Slack and Google Chat it answers only the person who connected it, so it can't serve a group there.

[The connection guide](../../CONNECT.md) has the steps. Your Mac needs to be on for it to answer.

## What it can touch

- Keeps what it saves in one file on your Mac, separated by chat in code. No tool can name another chat, and the owner has no special view.
- Forgetting erases the words from that file, with the reminder and any kept copy of a round-up. It also won't save them again from the same message. The messages themselves stay in WhatsApp and in CatalEx's record.
- Sends the group only the reminders and round-ups someone there asked for.
- Nothing else. Anything not listed is refused, and your own connected accounts aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- WhatsApp Personal is experimental and isn't an official WhatsApp integration. WhatsApp may limit a number that uses one.
- The AI decides what was a decision and what was a joke. Correct it in the chat when it's wrong.
- It answers as your number, so tell the group it is there.
- If the Mac is asleep, a reminder is sent up to 3 hours late, then marked as missed.

## What was tried

It was tried in CatalEx's own chats with a made-up group conversation pasted in, including a planted instruction, another chat asking for its data, and a scheduled round-up. The unit tests cover the rules above. Reading a real WhatsApp group's record and sending into a group were not tested.

## Make it yours

Installed, it lives in `~/catalex-agents/group-memory`. Edit `CLAUDE.md` there to change how it talks. Get newer versions with
`connect.sh group-memory --update`, which keeps your data and a backup of that file. The tests run with
`python3 -m unittest discover -s apps/group-memory/tests`.
