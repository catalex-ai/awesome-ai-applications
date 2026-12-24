# Event Host

Runs the guest side of a party, workshop or dinner. For hosts who are tired of answering "what time was it again?" and counting heads in a group chat.

Guests message it to see the details, say if they're coming, bring a plus-one and mention food needs. It answers their questions from what you told it and passes on the rest. When the
event is full it keeps a waiting list and fills places in order. Ask it any time how many are coming.

## Things to say

- host: "dinner on 6 March at 7, my place, 12 people, one plus-one each"
- host: "how many are coming, and any allergies?"
- host: "we're moving it to 8, let everyone know"
- guest: "I'm in, with my partner, one vegetarian"
- guest: "is there parking?"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/event-host/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- event-host
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it. At the end it shows an owner code. Send that to the agent from your own chat,
so it knows you.

Then tell it about the event. It shows you the invitation to share. Guests can answer once you say yes to it.


## How it was tested

Automatic tests cover sixteen guests answering at the same moment for five places, the waiting list, privacy between chats, approvals, reminders and sending limits. Setting
up and opening an event was tried in the CatalEx app. RSVPs, the waiting list, a guest claiming to be the host, a question to the host, a change of time and a reminder were tried with
Claude Code directly, with made-up guests. Real delivery to WhatsApp has not been tried.

## Where it works

Best on **WhatsApp** with your own number, for the people you choose, or a **web link** you put in the invitation. It also works on every other platform in
[the connection guide](../../CONNECT.md), but on Slack and Google Chat it answers only you, so guests can't use it there.

Your Mac needs to be on for it to answer.

## What it can touch

- Keeps the event, the guest list and the messages in its own folder on your Mac.
- Writes to guests only what you approved, word for word. The one message it sends by itself, "a place opened up", is shown to you before you open the event.
- Guests see their own answer and the facts you gave. They don't see who else is coming, or how many, unless you allow names.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- One chat is one identity. In a group or family chat, everyone there can see and change the answers given in it.
- A web link is open to anyone who has it. Someone could answer under several names; you see every answer and can remove one. Invitation words keep events apart, and
  you can require them.
- It can't write first to people on a web link or in the CatalEx app. They see news when they come back. It lists guests a message didn't reach.
- CatalEx lets an agent start about 20 messages an hour and 100 a day. A message to 60 guests takes about three hours, so plan reminders early, or raise the limits in CatalEx
  and tell the agent.
- If the Mac is off for more than three hours at reminder time, the reminder doesn't go by itself. The headcount says so, and you can still send it.
- When a place opens, it goes to the next guest who fits. If they can't be reached, they still hold it until you change that.

## Make it yours

Installed, it lives in `~/catalex-agents/event-host`. Edit `CLAUDE.md` there to change how it talks. Get
newer versions with `connect.sh event-host --update`, which keeps a backup of your file and all your data.
