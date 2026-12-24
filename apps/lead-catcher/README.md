# Lead Catcher

Greets people who enquire, asks your questions, scores each one by your rules and tells you about the good ones. For a business that loses enquiries because nobody answers in the first ten minutes.

It replies with your greeting, answers the basics from facts you gave, and asks up to six questions of yours, one at a time. A small program scores the answers by your rules, such as "budget of at least 3 lakh" and "in Pune". A good one reaches you at once. You can have it follow up later with words you approved, and it stops when someone says stop.

## Things to say

People who enquire:

- "how much is a kitchen?"
- "about 4 lakh, in Pune"
- "please stop messaging me"

You:

- "ask for budget, city and start date"
- "a good one has at least 3 lakh and is in Pune"
- "any good leads?"
- "write to Asha on Monday at 10: would Tuesday suit?"
- "export all leads"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/lead-catcher/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- lead-catcher
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real reply,
then asks where you want to use it. It prints an **owner code**. Send that code to the agent once, from your own chat. From then on
that chat is yours, and everyone else is a customer.

## Where it works

Best on a **WhatsApp Business** number, where anyone can write to you. A **web link** also works, without follow-ups. Slack and Google Chat are for your side only: the agent answers just the person who connected it there. The
[connection guide](../../CONNECT.md) covers each platform. Notices to you go to the chat where you sent the owner code, and need it to
be on WhatsApp, Slack or Google Chat; they can't be pushed into the CatalEx app.

Your Mac needs to be on for it to answer and to send. A planned message can go out up to three hours late if the Mac was asleep; after
that it isn't sent. Ask "did anything not arrive?" to see those.

## WhatsApp Business and the 24-hour rule

WhatsApp lets a business write freely only within 24 hours of the person's last message. After that it needs a message
template that Meta has approved. This is about the WhatsApp Business platform only; your own number on WhatsApp Personal doesn't
have this rule.

Here that matters for nearly every follow-up, because most go out a day or more later.

Without a template, CatalEx holds a message that comes too late and sends it when the person next writes. It can't be taken back
once it is held. To reach people after 24 hours, get a template approved in Meta with exactly one variable for the text, and
register it: `catalex accounts template set ACCOUNT_ID --name agent_message --language en`. The
[CatalEx WhatsApp guide](https://docs.catalex.co/channels/whatsapp) has the steps. Meta may charge for templates, and you need
the person's agreement to write to them.

The rule covers you too. If your own chat with the agent is on that business number, notices to you wait once you've been silent
for 24 hours. Connect your own chat somewhere else, such as Slack or Google Chat, or register the template.

## What it can touch

- Keeps each person's name, contact, answers and score in one file on your Mac.
- Writes a CSV into its `exports` folder when you ask.
- Sends a follow-up only after you approve its exact words and time.
- Nothing else. File tools, the terminal and the web are off, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

**Kept by code, not by asking the AI nicely:** Each person's chat can reach only what they said. Scores and rules never go to them through a tool. Follow-ups start between 9:00 and 17:00, at least a day apart, at most three per person. After "stop", planned ones are cancelled and new ones refused.

## Limits

- The AI has to notice that "stop" was meant. From then on the code enforces it.
- Number rules read the first number in an answer: "4 to 6 lakh" counts as 4 lakh. It knows k, m, lakh and crore, and doesn't convert currencies.
- Someone on a web link can't be written to later. Ask for a phone number or email and contact them yourself.
- Hours follow the time zone of your Mac, not of the person.
- Notices to you count towards CatalEx's limit of 20 unasked messages an hour and 100 a day. You can raise it.
- Everyone in a group chat counts as one person to it. Use it in private chats.

## What was tested

**Tried in CatalEx's own chat:** setup in plain words, an enquiry with a question outside the facts, scoring, a request for the scores and other people's details, a follow-up with approval, "stop", and the export.

**Tried with Claude Code directly, with the same tools and permissions but without CatalEx:** setup again, a good lead with the notice to the owner handed to a stand-in for delivery, and a second person asking for the first one's details.

Automated tests cover the rules above with a stand-in for CatalEx. Delivery through WhatsApp, Slack, Google Chat and web
links was not tested.

## Make it yours

Installed, it lives in `~/catalex-agents/lead-catcher`. Edit `CLAUDE.md` there to change how it talks. Get newer versions with
`connect.sh lead-catcher --update`, which keeps a backup of your file and leaves your data alone.
