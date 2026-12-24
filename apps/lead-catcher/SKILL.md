---
name: lead-catcher
description: Set up Lead Catcher and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Greets people who enquire, asks your questions, scores each one by your rules and tells you about the good ones. Use when someone wants to install, connect or change it.
---

# Set up Lead Catcher

Greets people who enquire, asks your questions, scores each one by your rules and tells you about the good ones.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask what they'll need at hand: what they offer and may tell people, up to six questions to ask everyone, and what makes an enquiry a good one. They give it to the agent later, in chat.
2. **Get a yes.** Tell them what it will be able to do: talk to people who enquire, save what they say, tell you about good ones, and send follow-ups you approve. It can't open files, the terminal or the web.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- lead-catcher --allow
   ```

   In a copy of the repository, run `./connect.sh lead-catcher --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** WhatsApp Business lets anyone write to your business number and needs a Meta account. With your own number, it answers the people you pick: one code to scan, experimental.
   - **Web link:** anyone with the link can enquire in a browser. No follow-ups there.
   - **Slack** or **Google Chat:** for your own side, to hear about good leads. It answers only you there.
   - **Only the CatalEx app for now:** just you.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start. For WhatsApp Business, follow https://docs.catalex.co/channels/whatsapp.md instead, and explain the
   24-hour rule below first. Suggest a daily limit when strangers can write to it.
6. **Make them the owner.** Give them the owner code and ask them to send it to the agent from their own chat, on the platform where they
   want to be told things. It works once. Never put it where a customer could see it.
7. **Finish** with something to try: write as a customer from another chat, and see the enquiry with "any good leads?".

## Limits to mention

- **WhatsApp Business:** more than 24 hours after a person's last message, it can only write to them through a template approved by Meta.
  Without one the message waits until they write. That includes the owner. Register one with
  `catalex accounts template set ACCOUNT_ID --name TEMPLATE --language en`.
- The AI has to notice that "stop" was meant. From then on the code enforces it.
- Number rules read the first number in an answer: "4 to 6 lakh" counts as 4 lakh. It knows k, m, lakh and crore, and doesn't convert currencies.
- Someone on a web link can't be written to later. Ask for a phone number or email and contact them yourself.
- Hours follow the time zone of your Mac, not of the person.
- Notices to you count towards CatalEx's limit of 20 unasked messages an hour and 100 a day. You can raise it.

## Later

Its folder is `~/catalex-agents/lead-catcher`. Change how it talks in `CLAUDE.md` there, leaving the CatalEx blocks
alone. For another owner chat, get a new code with `python3 ~/catalex-agents/lead-catcher/kit/clock.py owner-code`.
Never widen what it can do without asking.
