# Company Brain

A company's memory you can text. It reads the folders and Slack channels you choose, keeps a log of what was decided and why, and answers with the source, its date and a link.

Ask "how many days of leave do we get?" and it finds the line in the handbook. If two documents disagree, it says so and gives both dates. If a decision
was replaced, it gives the new one. If nothing answers the question, it says it doesn't know.

## Things to say

- "read the folder /Users/me/Handbook, and share it with everyone"
- "read #operations on Slack"
- "we decided to ship on Tuesdays instead of Fridays, because support is quiet then"
- "what did we decide about pricing, and what was it before?"
- "what do you know about the supplier audit?"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/company-brain/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- company-brain
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real reply,
then asks where you want to use it. At the end it prints an **owner code**. Send it to the agent once, from your own direct
chat, never in a group: everybody in a chat that has sent the code counts as the owner.

For Slack channels, also run `python3 ~/catalex-agents/company-brain/kit/slack.py setup` on the Mac. It opens a link that creates a small Slack app of your own, and asks for its
key without showing it. Then type `/invite` in each channel you want it to read.

## Where it works

Best on **WhatsApp**: you and the people or groups you pick can ask it. A **web link** lets anyone who has the link ask. On **Slack** and **Google Chat** it
answers only you. All of them are in [the connection guide](../../CONNECT.md). Your Mac needs to be on for it to answer.

## Private and shared

Everything is **private** until you say it's **shared**. Private is for your own chats. Shared can be read by everyone who can message the agent. This is checked
by the code each time it looks something up, not left to the AI:

- Only you can add, share or remove a folder, a channel or a decision.
- What someone else tells it waits until you accept it.
- A folder can't be on both shelves, and people other than you never see paths on your Mac.

## How it keeps up

It reads its sources again every morning at 7, and when someone asks something and the last look is older than 10 minutes (an hour for Slack). New and changed
documents replace the old text, and deleted ones are forgotten. If a folder is missing or empty, or Slack can't be reached, it keeps what it had and tells you.
After an update it compares what changed with your current decisions, and messages you if they disagree.

| It reads | How |
| --- | --- |
| Markdown, text, CSV, TSV | directly; table rows keep their column names |
| Word (.docx, .doc), RTF, OpenDocument, HTML | with textutil, part of macOS |
| PDF with real text | with PDFKit, part of macOS |
| Slack channels | the last 90 days, a message with its replies at a time |

## What it can touch

- Reads the folders you name. It skips hidden files, links to other places, and files over 30 MB. It never changes a document.
- Keeps a searchable copy and the decision log in `data/` in its own folder on your Mac.
- On Slack it can read the channels its app is invited to and people's names. It has no permission to post. The key is in your Keychain.
- Nothing else. It has no web search and can't open files by itself. The parts it finds are read by Claude through your account, and CatalEx Cloud
  carries the messages.

## Limits

- It finds words, not meanings. It tries other words, but "time off" may miss a page that only says "leave".
- It doesn't read scanned PDFs, Excel or PowerPoint files, or photos. Save a sheet as CSV. Ask "what couldn't you read?" for the list.
- A document's date is the day the file last changed, which isn't always the day it was written.
- It spots contradictions by comparing what it finds. It can miss one, so check before you rely on it for something big.
- Slack: messages older than 90 days when you add a channel aren't read. A changed reply inside a thread is noticed only when the thread gets a new one.
  A busy channel takes several updates to read the first time.
- A morning message reaches WhatsApp, Slack or Google Chat, not the CatalEx app. The update itself happens anyway.

Tested with automated tests, including a pretend Slack, and in real chats in the CatalEx app with a made-up handbook. A real Slack workspace and WhatsApp delivery haven't been tried.

## Make it yours

Installed, it lives in `~/catalex-agents/company-brain`. Edit `CLAUDE.md` there to change how it behaves. Get newer versions with
`connect.sh company-brain --update`, which keeps a backup of your file and leaves `data/` alone. To start over, delete `data/agent.db`.
