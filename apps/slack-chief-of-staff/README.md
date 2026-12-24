# Slack Chief of Staff

Tells you what needs you on Slack, so you don't have to read all of it. It remembers what you promised and who you're waiting for, and writes replies you approve.

Ask "what needs me?" and you get the people waiting for an answer, what each one wants, and a link. The rest is one line. It works for you alone.

## Things to say

- "what needs a reply?"
- "what changed in #launch and #operations today?"
- "what did I promise this week?"
- "who am I waiting on?"
- "find where we agreed the audit date"
- "tell Ravi I'll have it by Friday" (you see the exact words first)
- "send me a brief at 8:30 on weekdays"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/slack-chief-of-staff/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- slack-chief-of-staff
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real reply,
then asks where you want to use it. At the end it prints an **owner code**. Send it to the agent once, from your own direct
chat, never in a group: everybody in a chat that has sent the code counts as the owner.

Then connect Slack: run `python3 ~/catalex-agents/slack-chief-of-staff/kit/slack.py setup` on the Mac. It opens a link that creates a small Slack app of your own and
asks for its key without showing it. Some workspaces need an admin to approve the app.

## Where it works

Best on **WhatsApp**: your brief arrives on your phone. It also works on **Slack** and **Google Chat**, where it answers only you, in
[the connection guide](../../CONNECT.md). Use a direct chat, not a channel, because others can read what it says there. In the CatalEx app it answers
when you ask, but a brief can't be delivered there. Don't give it a web link. Your Mac needs to be on.

## How it works

- **Needs a reply:** direct messages, mentions, and threads you wrote in, where someone else wrote last. Once you answer on Slack, it drops off the list.
  "Later" sets one aside until someone writes there again.
- **Promises and waiting:** it reads what you wrote, notes clear promises with their link and due date, and tells you when someone has written there since.
- **Replies:** you get a numbered draft with where it goes and the exact words. It's posted under your name only after your yes, once, unchanged. A new wording is a new draft.
- **Alone:** every tool checks that the chat is the owner's. A brief that runs by itself can never post.

## What it can touch

It uses your own Slack key, so it sees what you see. These are the permissions it asks for, and why:

| Permission | Why |
| --- | --- |
| `search:read` | find messages, mentions of you and what you wrote |
| `im:history`, `mpim:history`, `channels:history`, `groups:history` | read a conversation to see if you answered, and your chosen channels |
| `channels:read`, `groups:read`, `users:read` | names of channels and people |
| `im:write`, `chat:write` | open a direct message and post a reply you approved |

It can't delete or edit messages, or change anything else on Slack. The key is in your Keychain. On your Mac, in `data/`, it keeps the list of open conversations with their last few
messages, your promises and your drafts, and no other copy of your Slack. What it reads goes to Claude through your account, and CatalEx Cloud carries the messages.

## Limits

- Slack's search needs the words that are in the message. It tries a few versions, and says so when it finds nothing.
- A direct message is found through Slack's search, which can lag a minute behind.
- It opens up to 40 conversations per look, and tells you if there were more. Replies inside threads of a direct message aren't checked.
- The code makes sure that only a numbered draft goes out, unchanged, once, and only from your live chat. Whether you said yes is what the AI understood from your
  words, so answer clearly.
- What is urgent, and what counts as a promise, is the AI's judgement. Skim the list now and then.
- Tags such as @channel in a draft are sent as plain text, so it can't ping people.
- It looks when you ask or at your brief time. It isn't an alarm.

Tested with automated tests against a pretend Slack, and in real chats in the CatalEx app without a Slack account connected. A real Slack workspace hasn't been tried.

## Make it yours

Installed, it lives in `~/catalex-agents/slack-chief-of-staff`. Edit `CLAUDE.md` there to change how it behaves. Get newer versions with
`connect.sh slack-chief-of-staff --update`, which keeps a backup of your file and leaves `data/` alone. To disconnect Slack, run `python3 ~/catalex-agents/slack-chief-of-staff/kit/slack.py forget` and delete the app at api.slack.com.
