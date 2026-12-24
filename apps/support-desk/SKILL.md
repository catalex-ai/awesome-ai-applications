---
name: support-desk
description: Set up Support Desk and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Answers customers from your own documents, and hands anything hard to you with a ticket. Use when someone wants to install, connect or change it.
---

# Set up Support Desk

Answers customers from your own documents, and hands anything hard to you with a ticket.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask what they'll need at hand: what customers ask most, and which documents answer it (returns, delivery, prices, hours). They give it to the agent later, in chat.
2. **Get a yes.** Tell them what it will be able to do: answer customers from the documents you give it, keep tickets, and send customers the answers you approve. It can't open other files, the terminal or the web.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- support-desk --allow
   ```

   In a copy of the repository, run `./connect.sh support-desk --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Web link (recommended):** customers chat in a browser from a link on your site.
   - **WhatsApp Business:** customers write to your business number. Needs a Meta account.
   - **WhatsApp:** the people you pick message your own number. One code to scan. Experimental.
   - **Slack** or **Google Chat:** for your own side, to hear about tickets and answer them. It answers only you there.
   - **Only the CatalEx app for now:** just you.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start. For WhatsApp Business, follow https://docs.catalex.co/channels/whatsapp.md instead, and explain the
   24-hour rule below first. Suggest a daily limit when strangers can write to it.
6. **Make them the owner.** Give them the owner code and ask them to send it to the agent from their own chat, on the platform where they
   want to be told things. It works once. Never put it where a customer could see it.
7. **Finish** with something to try: paste one document, then ask a question about it from another chat or the web link.

## Limits to mention

- **WhatsApp Business:** more than 24 hours after a person's last message, it can only write to them through a template approved by Meta.
  Without one the message waits until they write. That includes the owner. Register one with
  `catalex accounts template set ACCOUNT_ID --name TEMPLATE --language en`.
- It is told to answer only from your documents, and the lines it finds are chosen by code. How it words the answer is still up to the AI, so read some chats in the first days.
- It finds words, not meanings. If customers say "send back" and your document says "return", add both words.
- It reads text, Markdown, CSV, HTML and Word files. For a PDF, paste the text.
- Someone on a web link can't be written to later. They see the answer when they open the same page in the same browser and ask. CatalEx keeps web chats for 24 hours, and tickets stay here.
- One chat can have three open tickets.

## Later

Its folder is `~/catalex-agents/support-desk`. Change how it talks in `CLAUDE.md` there, leaving the CatalEx blocks
alone. For another owner chat, get a new code with `python3 ~/catalex-agents/support-desk/kit/clock.py owner-code`.
Never widen what it can do without asking.
