# Life Admin

Remembers what runs out, what renews and what needs a service, and reminds you in good time.

Passports, insurance, warranties, subscriptions, the car, the boiler. Tell it, or send a photo or PDF: it finds the dates, checks
them with you, then reminds you early enough to do something about it. It also adds up what it all costs in a year.

## Things to say

- "my passport expires on 3 May 2031"
- (send a photo of an insurance letter)
- "when does my passport expire?"
- "the car was serviced today"
- "what do I pay for subscriptions in a year?"
- "what's coming up?"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/life-admin/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- life-admin
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## When it reminds you

| What | Days before |
| --- | --- |
| Passport and other documents | 270, 90 and 30 |
| Insurance, vehicle | 30 and 7 |
| Warranty | 30 |
| Subscription | 7 and 1. Monthly ones only if you ask |
| Home upkeep | 7, and on the day |

Reminders come at 9:00 in the Mac's time zone. If something passes its date and you haven't said it's done, it asks once more a week later.
Tell it if you want other days.

## Where it works

Best on **WhatsApp Personal**, where you can photograph a letter and send it. On Slack and Google Chat it answers only the person who connected it.
Reminders don't arrive in the CatalEx app. On WhatsApp Business they arrive only within 24 hours of your last message.

[The connection guide](../../CONNECT.md) has the steps. Your Mac needs to be on for it to answer.

## What it can touch

- Stores names, dates, costs and at most the last 4 characters of a number. The code cuts longer numbers out of everything before saving, so a full passport or card number is never in its file.
- What it reads from a photo or PDF stays unconfirmed, with no reminders, until you've checked it.
- Keeps each chat's list apart, in one file on your Mac. Erasing something erases its reminders too.
- Opens only photos and PDFs sent to it. The code ties each file to the chat that first opens it, so nobody else can read it, even if they know its name.
- Nothing else. Anything not listed is refused, and your own connected accounts aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- The photo itself, and anything you type, stays in the chat and in CatalEx's history. Delete it there if it shows an ID.
- The number cutting works on patterns, so phone numbers are cut too, and a very short ID number could get through.
- Yearly costs are what you told it, projected over a year. It isn't connected to a bank or to email.
- From a long PDF it sees pictures of the first 4 pages, and the text of the rest if the file has any.
- It never cancels, pays or renews anything, and it isn't legal or tax advice.
- If the Mac is off when a reminder is due for more than 3 hours, that one is missed. Asking "what's coming up?" shows it.

## What was tried

It was tried with Claude Code directly, not yet inside CatalEx: a made-up insurance letter as a PDF and as a picture, with a planted instruction in it, confirming, yearly costs, a reminder, the scheduled look ahead, and a second person asking for the first one's list and PDF. The unit tests cover the rest. Sending a file through WhatsApp or Slack, and delivery of reminders there, were not tested.

## Make it yours

Installed, it lives in `~/catalex-agents/life-admin`. Edit `CLAUDE.md` there to change how it talks. Get newer versions with
`connect.sh life-admin --update`, which keeps your data and a backup of that file. The tests run with
`python3 -m unittest discover -s apps/life-admin/tests`.
