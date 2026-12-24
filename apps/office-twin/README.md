# Office Twin

An assistant that answers colleagues for you while you work. It uses only facts you approved, and asks you about everything else.

A colleague asks where the launch deck is, and it tells them. They ask if you can join on Thursday, and it says it will check with you. You get the question with
a suggested reply, say "send it" or change the words, and the answer goes back to them. Whatever it doesn't know is left in brackets, and it won't send a reply that still has any. Next time that person asks, it knows.

It always says it is your assistant. It never pretends to be you.

## Things to say

- "tell everyone the launch deck is in the Design folder"
- "only sales may know the launch moves to June"
- "what's waiting for me?"
- "send draft 5" or "say Friday instead of Thursday"
- "put person 3 in sales"

## Not the Digital Twin

[Digital Twin](../digital-twin/README.md) is a personal one: it speaks **as you**, in your voice, about your life, from a brain it builds out of your notes and chats.
Office Twin speaks **for you**, as an assistant, about work. It never says "I" for you, it holds back questions instead of answering in character, and it learns
only from answers you approved. The two share nothing.

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/office-twin/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- office-twin
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real reply,
then asks where you want to use it. At the end it prints an **owner code**. Send it to the agent once, from your own direct
chat, never in a group: everybody in a chat that has sent the code counts as the owner.

Then tell it your name, and a few things people often ask.

## Where colleagues reach it

- **WhatsApp**: the people and groups you pick write to your number, and it answers there. In a group it answers when mentioned.
- **A web link**: anyone who has the link. Approved answers can't be pushed to a browser, so they come back to the same chat and ask.
- **Slack**: run `python3 ~/catalex-agents/office-twin/kit/slack.py setup` on the Mac to create a small Slack app of your own. The agent then reads direct messages you haven't
  answered, mentions of you in channels the app is invited to, and messages to the app itself. It replies by direct message **from the app, never from your name**.
  Say "check Slack at 9, 12 and 3 on weekdays" to have it look by itself.

Your own chat with it can be on any platform in [the connection guide](../../CONNECT.md). The Slack and Google Chat connections there answer only you. New questions are
sent to you on WhatsApp, Slack or Google Chat; in the CatalEx app, ask "what's waiting?". Your Mac needs to be on.

## Who may know what

You decide for each fact: only you, everyone, a group such as sales, or one person. The code checks this before the AI sees anything:

- A colleague is known by their chat or Slack account. Typing "I'm the manager" changes nothing.
- Only you put people in groups. In a chat, a name is just what they typed, so make sure it's them first.
- Questions that mention money, commitments, personal matters or sensitive topics always come to you, even if a fact would fit.
- A held answer goes out only as a numbered draft you said yes to, word for word. If the draft changed, the old number no longer works.
- What it learns from an answer is for that one person, unless you say otherwise.

On Slack, everything waits for your yes at first. If you say "answer Slack by yourself", it may send one of your approved facts, word for word, to someone who may
know it, or a line that it's checking with you. Nothing else.

## What it can touch

- Keeps facts, questions and answers in `data/` in its own folder on your Mac.
- On Slack: reads your direct messages, the channels its app is in and people's names, and sends direct messages as the app. The keys are in your Keychain.
- Nothing else. It has no web search and can't open files. It runs through your Claude account, and CatalEx Cloud carries the messages.

## Limits

- It recognises sensitive topics by English words. The AI is also told to hold them, but in other languages that is an instruction, not a lock.
- In a chat, the AI writes the answer from the facts it was given. It's told to stick to them. It can't show a fact the person may not know, but it could put one badly.
- The code makes sure that only a numbered draft goes out, unchanged, once, and only from your own live chat. Whether you said yes is what the AI understood from
  your words, so answer clearly.
- Everybody in a WhatsApp group is one "person" to it.
- One person can have 5 questions waiting, to keep strangers from flooding you.
- On Slack it looks when you ask or at the times you set, not the moment a message arrives. It checks 40 direct chats per look, longest unchecked first,
  and the first look goes back one day. Group direct messages aren't read.

Tested with automated tests, including a pretend Slack, and in real chats in the CatalEx app between an owner and colleagues. A real Slack workspace and WhatsApp delivery haven't been tried.

## Make it yours

Installed, it lives in `~/catalex-agents/office-twin`. Edit `CLAUDE.md` there to change how it behaves. Get newer versions with
`connect.sh office-twin --update`, which keeps a backup of your file and leaves `data/` alone.
