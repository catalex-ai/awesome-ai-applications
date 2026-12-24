# Approval Desk

Handles requests for leave, expenses and purchases in chat, from asking to the recorded answer. For small teams where approvals get lost in messages.

Someone writes "can I have next Thursday and Friday off?". It asks for what's missing, checks your rules, shows who else in the team is away, and sends it to the
right approver, who answers "approve 12". The person hears back, slow approvers get a reminder each workday, and every step lands in a log nobody can edit, which you can save as CSV.

## Things to say

- "I'd like 3 to 5 March off, family visit"
- "expense, 48.20 for a taxi to the client"
- "what's waiting for me?" and "approve 12", or "decline 13, stock count that week"
- owner: "purchases above 500 go to Kim", "give 14 to Lee, Kim is away", "export the log"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/approval-desk/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- approval-desk
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it. At the end it shows an owner code. Send that to the agent from your own chat,
so it knows you.

Then tell the agent, in your chat: your currency, the people with their team and approver, and what can be asked for with its rules. It shows you
every message it will ever start by itself. Nothing is sent until you approve that wording.


## Who can decide

- Nobody proves who they are by typing a name. You give each person a one-time code; the chat it is sent from becomes theirs. On Slack, it's the account Slack says
  wrote the message.
- An approver's chat can't decide until you confirm that it's their own direct chat and not a group.
- Each request names one approver, and only that person's chat or account can answer it, once. The one who asked can never be the approver: the code refuses it, and so does the database.
- You can hand a waiting request to someone else. That is in the log too.

## How it was tested

Automatic tests cover all of the rules above, two answers at the same moment, tampering with the log, and the whole Slack conversation against a stand-in for Slack. The
owner's setup was tried in the CatalEx app. A whole request and decision, a stranger claiming to be the approver, approving one's own request, instructions hidden in a request, the
reminder, and a request by Slack message (with a stand-in for Slack) were tried with Claude Code directly, with made-up people. Real delivery to WhatsApp and Slack has not been tried.

## Where it works

Best on **WhatsApp** with your own number, or a **web link** for people who don't use it. Both let the whole team talk to it. It also works on every other platform in
[the connection guide](../../CONNECT.md), but on Slack and Google Chat a CatalEx agent answers only the person who connected it.

**A team on Slack** can still use it, through a small Slack app of your own. Run `python3 kit/slack.py setup` in `~/catalex-agents/approval-desk`, then tell the
agent whose account is whose and "check Slack every hour". Colleagues message that app; the agent reads it once an hour and answers there.

Your Mac needs to be on for it to answer.

## What it can touch

- Keeps people, requests, decisions and the log in its own folder on your Mac.
- Messages people on your list, about their own requests, in the wording you approved.
- With your Slack app: sends direct messages, reads the direct messages people send to that app, and sees names in the workspace. No channels.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- Each person needs a code sent once from their own chat, or a linked Slack account. Someone who isn't on the list can't ask for anything.
- CatalEx tells the agent which chat a message comes from, not whether a person or a group is in it. That is why you confirm each approver's chat. If you
  confirm a group, everybody in it can decide. Someone holding an approver's unlocked phone can too.
- A decision is final. The person can cancel and ask again.
- The log can't be changed by the agent or by anyone in a chat. Someone with full access to the Mac's files could still rebuild it, so export it now and then and
  keep the copy, with its last seal, somewhere else.
- It doesn't store receipt pictures, only a receipt number or link. One currency. Working days are Monday to Friday, without public holidays.
- People on a web link or in the CatalEx app can't be written to first. They see the answer when they ask.
- CatalEx lets an agent start about 20 messages an hour and 100 a day, so a busy hour is spread out. On Slack, answers are read once an hour, not at once.

## Make it yours

Installed, it lives in `~/catalex-agents/approval-desk`. Edit `CLAUDE.md` there to change how it talks. Get
newer versions with `connect.sh approval-desk --update`, which keeps a backup of your file and all your data.
