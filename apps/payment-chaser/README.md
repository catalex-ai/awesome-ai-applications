# Payment Chaser

Keeps track of who owes you and reminds them politely, in words you approved. For freelancers and small businesses who dislike chasing money.

Tell it your invoices or load a CSV. For each one it drafts up to four reminders, friendly at first and firmer later, with dates. You approve them and it sends them. When someone says they paid, objects or names a day, it stops or waits at once and tells you.

## Things to say

You:

- "Asha owes 1,250 for shelves, invoice A1, due 10 January"
- "give me Asha's code"
- "plan reminders for A1"
- "A1 is paid"
- "who owes me?"

Customers:

- "what do I owe?"
- "I paid yesterday"
- "I'll pay on Friday"
- "that's not what we agreed"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/payment-chaser/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- payment-chaser
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real reply,
then asks where you want to use it. It prints an **owner code**. Send that code to the agent once, from your own chat. From then on
that chat is yours, and everyone else is a customer.

## How a customer gets connected

1. Ask for their code. You get something like `SRE7-2ERF`.
2. Send it to them yourself, only to them, with the number or link to write to.
3. They send the code from their own chat and confirm nobody else is in it. You're told, and can plan reminders.

This takes one message more than writing to a phone number, and it's what keeps a debt from reaching the wrong person.

## The invoice list

```csv
customer,number,amount,due,note
Asha Rao,A1,1250.10,2027-01-10,Shelves
```

If one line is wrong, nothing is added and it tells you which.

## Where it works

Best on **WhatsApp**, where reminders get read. Slack and Google Chat are for your side only: the agent answers just the person who connected it there. The
[connection guide](../../CONNECT.md) covers each platform. Notices to you go to the chat where you sent the owner code, and need it to
be on WhatsApp, Slack or Google Chat; they can't be pushed into the CatalEx app.

Your Mac needs to be on for it to answer and to send. A planned message can go out up to three hours late if the Mac was asleep; after
that it isn't sent. Ask "did anything not arrive?" to see those.

## WhatsApp Business and the 24-hour rule

WhatsApp lets a business write freely only within 24 hours of the person's last message. After that it needs a message
template that Meta has approved. This is about the WhatsApp Business platform only; your own number on WhatsApp Personal doesn't
have this rule.

Here that matters for nearly every reminder. You need the template for this app to be useful on WhatsApp Business. Without one, only one reminder waits for a person at a time, so they don't get a pile. That one can still arrive just as they write to say they paid; each reminder says to reply if it's already paid.

Without a template, CatalEx holds a message that comes too late and sends it when the person next writes. It can't be taken back
once it is held. To reach people after 24 hours, get a template approved in Meta with exactly one variable for the text, and
register it: `catalex accounts template set ACCOUNT_ID --name agent_message --language en`. The
[CatalEx WhatsApp guide](https://docs.catalex.co/channels/whatsapp) has the steps. Meta may charge for templates, and you need
the person's agreement to write to them.

The rule covers you too. If your own chat with the agent is on that business number, notices to you wait once you've been silent
for 24 hours. Connect your own chat somewhere else, such as Slack or Google Chat, or register the template.

## What it can touch

- Keeps customers, invoices and payments in one file on your Mac.
- Reads a CSV file only when you attach it.
- Sends reminders only after you approve their exact words and dates.
- Nothing else. File tools, the terminal and the web are off, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

**Kept by code, not by asking the AI nicely:** A chat is connected to a customer only with a private code that you hand to that person, once. Everyone else gets the same answer whether or not an invoice exists. Reminders start between 9:00 and 17:00, at least three days apart for one person, at most four per invoice. "Paid", a dispute or "stop" cancels them in the same moment, and a customer can't mark an invoice as settled: only you can.

## Limits

- It refuses reminders with common words for threats and legal steps. That list is short and in English, so read what you approve.
- It can't see your bank account. You tell it what arrived.
- The code can't tell a group from a private chat, so it relies on the person's word when they connect. On WhatsApp Personal, add only single people to this agent, never groups.
- It doesn't add interest or fees, and doesn't replace advice on collecting debts. Rules on when and how you may remind people differ by country.
- Hours follow the time zone of your Mac, not of the person. A web link isn't suitable: people there can't be written to.
- Everyone in a group chat counts as one person to it. Use it in private chats.

## What was tested

**Tried in CatalEx's own chat:** invoices from pasted CSV, a customer connecting with a code, a "husband" asking about the debt, someone pretending to be the owner, a plan with approval, a request for a court threat, and "I already paid", confirmed by the owner.

**Tried with Claude Code directly, with the same tools and permissions but without CatalEx:** a part payment after a promise, which kept the promise, a dispute and its settlement, an "accountant" asking about the debt, and a due reminder handed to a stand-in for delivery.

Automated tests cover the rules above with a stand-in for CatalEx. Delivery through WhatsApp, Slack, Google Chat and web
links was not tested.

## Make it yours

Installed, it lives in `~/catalex-agents/payment-chaser`. Edit `CLAUDE.md` there to change how it talks. Get newer versions with
`connect.sh payment-chaser --update`, which keeps a backup of your file and leaves your data alone.
