# Calendar Manager

Your Google Calendar by chat: see your week, find time, and add, move or cancel events after you've said yes to the exact change.

It spots clashes, keeps your focus time free and gets time zones and clock changes right. If you turn it on, other people
can ask your agent for a time: they see when you're free and nothing about why you're not, and nothing is booked until you say yes.

## Things to say

- "how does next week look?"
- "move the budget review to Tuesday at 11:30"
- "find me two hours before Friday"
- "protect 9 to 11 every weekday"
- "let people book 30 minutes with me, 10 to 4 on weekdays"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/calendar-manager/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- calendar-manager
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Connect your calendar

It uses your own Google key, so your calendar goes from Google to your Mac and nowhere else on the way in.

1. In [Google Cloud](https://console.cloud.google.com), make a project and enable the Google Calendar API.
2. Set up the consent screen, with yourself as a test user. Then create an OAuth client of the type "Desktop app" and download its file.
3. Run `python3 kit/google.py setup KEY.json` in `~/catalex-agents/calendar-manager`, and sign in.
4. Send the owner code from the installer to the agent, once, from your own private chat with it.

While the Google project is in testing, Google ends the sign-in after 7 days. Publish the project to avoid that.

## Where it works

Best on **WhatsApp Personal**, where you can use it yourself and let the people you choose ask for a time. A **web link** also works for
people asking for times. On Slack and Google Chat it answers only the person who connected it.

[The connection guide](../../CONNECT.md) has the steps. Your Mac needs to be on for it to answer.

## What it can touch

- Asks Google for one permission: events on calendars you own. No email, contacts or files. The sign-in stays in your Mac's Keychain.
- Every change is first a draft. The code does that draft once, only in your chat, only while it is fresh, and only if the event hasn't changed since. It can't do it seconds after the draft, or in a scheduled run.
- If an event has guests, it won't draft anything until told whether Google should email them.
- Other chats can't reach any tool that shows or changes events. They get free times, and can ask for one. The answer they get is the exact message you approved.
- Nothing else. Anything not listed is refused, and your own connected accounts aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It uses your main calendar only. Events in other calendars don't count as busy.
- It can't change an event someone else organises. Answer those in Google Calendar.
- For a repeating event it changes one time, or the time of day of all of them. Not "this and all later ones".
- Whoever is in a chat you confirm with the owner code can use it as you. Don't send the code in a group.
- The code can't read your yes itself. It relies on the AI to wait for one, and makes it hard to skip.
- Free times show when you're busy, though never why.

## What was tried

It was tried in CatalEx's own chats against a stand-in calendar, as the owner and as a stranger. The unit tests use the same stand-in and cover clock changes, all-day and repeating events. A real Google account and message delivery were not tested.

## Make it yours

Installed, it lives in `~/catalex-agents/calendar-manager`. Edit `CLAUDE.md` there to change how it talks. Get newer versions with
`connect.sh calendar-manager --update`, which keeps your data and a backup of that file. The tests run with
`python3 -m unittest discover -s apps/calendar-manager/tests`.
