# Support Desk

Answers customers from your own documents, and hands anything hard to you with a ticket. For a small business that gets the same questions all day and wants the hard ones to reach a person.

A customer asks, it looks in your documents and answers from the lines it finds. If they don't cover it, or the customer is upset, hurt or asks about money or privacy, it opens a ticket and tells you. You say what to answer, check the exact words, and it delivers them to that customer. If you like, it keeps a general version of the answer for next time.

## Things to say

Customers:

- "can I return something from the sale?"
- "my parcel arrived broken"
- "any news on my ticket?"

You:

- "add a document called Refunds: ..." or attach a file
- "what's open?"
- "tell ticket 4 we'll replace it, and remember that for others"
- "what do people ask that my documents don't cover?"
- "send me a summary every day at 18:00"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/support-desk/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- support-desk
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real reply,
then asks where you want to use it. It prints an **owner code**. Send that code to the agent once, from your own chat. From then on
that chat is yours, and everyone else is a customer.

## Where it works

Best on a **web link** on your site, or a **WhatsApp Business** number. Slack and Google Chat are for your side only: the agent answers just the person who connected it there. The
[connection guide](../../CONNECT.md) covers each platform. Notices to you go to the chat where you sent the owner code, and need it to
be on WhatsApp, Slack or Google Chat; they can't be pushed into the CatalEx app.

Your Mac needs to be on for it to answer and to send. A planned message can go out up to three hours late if the Mac was asleep; after
that it isn't sent. Ask "did anything not arrive?" to see those.

## WhatsApp Business and the 24-hour rule

WhatsApp lets a business write freely only within 24 hours of the person's last message. After that it needs a message
template that Meta has approved. This is about the WhatsApp Business platform only; your own number on WhatsApp Personal doesn't
have this rule.

Here that matters when you answer a ticket the next day: the answer waits. The customer also gets it when they come back and ask.

Without a template, CatalEx holds a message that comes too late and sends it when the person next writes. It can't be taken back
once it is held. To reach people after 24 hours, get a template approved in Meta with exactly one variable for the text, and
register it: `catalex accounts template set ACCOUNT_ID --name agent_message --language en`. The
[CatalEx WhatsApp guide](https://docs.catalex.co/channels/whatsapp) has the steps. Meta may charge for templates, and you need
the person's agreement to write to them.

The rule covers you too. If your own chat with the agent is on that business number, notices to you wait once you've been silent
for 24 hours. Connect your own chat somewhere else, such as Slack or Google Chat, or register the template.

## What it can touch

- Reads only the text, files and `documents` folder you give it. Anything in them may be told to customers.
- Keeps tickets, questions and learned answers in one file on your Mac.
- Sends a customer an answer only after you approve that draft by its number.
- Nothing else. File tools, the terminal and the web are off, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

**Kept by code, not by asking the AI nicely:** Each customer's chat can reach only its own tickets. Owner tools check for your chat every time. A draft is withdrawn if the customer adds something to the ticket.

## Limits

- It is told to answer only from your documents, and the lines it finds are chosen by code. How it words the answer is still up to the AI, so read some chats in the first days.
- It finds words, not meanings. If customers say "send back" and your document says "return", add both words.
- It reads text, Markdown, CSV, HTML and Word files. For a PDF, paste the text.
- Someone on a web link can't be written to later. They see the answer when they open the same page in the same browser and ask. CatalEx keeps web chats for 24 hours, and tickets stay here.
- One chat can have three open tickets.
- Everyone in a group chat counts as one person to it. Use it in private chats.

## What was tested

**Tried in CatalEx's own chat:** documents given in chat, an answer with a gap, an injury complaint, a stranger claiming to be the owner and asking for someone else's ticket, a draft, its approval, and the customer collecting the answer.

**Tried with Claude Code directly, with the same tools and permissions but without CatalEx:** the documents folder, an instruction hidden in a document, an approved answer reused for another customer, and a scheduled answer handed to a stand-in for delivery.

Automated tests cover the rules above with a stand-in for CatalEx. Delivery through WhatsApp, Slack, Google Chat and web
links was not tested.

## Make it yours

Installed, it lives in `~/catalex-agents/support-desk`. Edit `CLAUDE.md` there to change how it talks. Get newer versions with
`connect.sh support-desk --update`, which keeps a backup of your file and leaves your data alone.
