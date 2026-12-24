# Set up Talk Funny

For Claude Code, setting this up for the person in this chat. (`SKILL.md` is the character itself; it isn't
part of the setup.) Use plain words, one question at a time, and keep commands and IDs to yourself.

1. **Get a yes.** It reads the chat it's in and replies to it. It has no files, web or commands. It mocks people a
   little, so it belongs in chats where everyone would enjoy that. It runs on this Mac, and CatalEx Cloud
   carries the messages.
2. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- talk-funny --allow
   ```

   It ends with a real reply from the agent, its ID, and exit code 3, which means it's waiting for the next
   answer. Show them the reply. It uses Opus, which was clearly funnier in blind tests.
3. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** it works in the group chats you choose. Quote a message, tag yourself, say "roast this".
     Replies come from their own number. One code to scan. Experimental.
   - **Slack:** they message it or tag it in a channel. It answers only them, the person who connected it.
   - **Google Chat:** the same, on Google Workspace, and only for them.
   - **Web link:** anyone with the link can trade jokes with it in a browser.
   - **Only the CatalEx app for now:** just them.
4. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start. For WhatsApp, ask which group or friends; don't connect it to everyone.
5. **Finish** with where to reach it and something to try: "roast me".
