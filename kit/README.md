# The kit

Shared parts for agents that keep data, act on a schedule or work with several people.
`connect.sh` copies this folder into each agent that sets `KIT=yes`, so an installed agent
stands alone. Python 3.9 or later, macOS, standard library only.

| File | What it gives an agent |
| --- | --- |
| `mcp.py` | `@mcp.tool` turns a typed, documented function into a tool. `mcp.serve(name)` runs the server. `mcp.Refused("why")` explains a refusal |
| `store.py` | One SQLite file in `data/`. `store.tables(sql)`, `store.change()`, `store.rows()`, `store.one()`, `store.setting()` |
| `people.py` | `people.here()` is this chat, told by CatalEx and never by a message. `people.need_owner()`. Tools: `confirm_owner`, `act_for` |
| `clock.py` | Tools: `time_now`, `remind`, `schedule_work`, `scheduled`, `unschedule`. A background service runs what is due |
| `library.py` | Searchable documents with source, link, date and line. `put`, `search`, `remove`, `sources`, on separate shelves |
| `slack.py` | Message people, post, read replies and channels through the person's own Slack app. Needs `slack.json` |
| `google.py` | Signed requests to Google Calendar, Gmail and others. Needs `google.json` |
| `keys.py`, `web.py` | Secrets in the Keychain. HTTPS requests with plain errors |

## An agent

`agent/server.py`:

```python
from kit import clock, mcp, people, store  # importing clock and people adds their tools

store.tables("CREATE TABLE IF NOT EXISTS notes(ref TEXT NOT NULL, text TEXT NOT NULL);")


@mcp.tool
def add_note(text: str) -> str:
    """Save a note for this chat."""
    ref = people.here()
    with store.change() as db:
        db.execute("INSERT INTO notes VALUES(?,?)", (ref, text))
    return "Saved."


if __name__ == "__main__":
    mcp.serve("notes")
```

`agent/.mcp.json`: `{"mcpServers": {"desk": {"command": "python3", "args": ["server.py"]}}}`

`agent/.claude/settings.json`:
`{"enableAllProjectMcpServers": true, "permissions": {"allow": ["mcp__desk"], "deny": ["Edit(./CLAUDE.md)", "Edit(./.claude/**)", "Edit(./kit/**)"]}}`

`agent/app.conf`: `KIT=yes`, and `CLOCK=yes` if it uses the scheduler.

## Rules that keep people's data safe

- The code decides who may see and do what. Instructions in `CLAUDE.md` only shape how the agent talks.
- Take the chat from `people.here()`, never from an argument. A group or thread is one chat, so what is saved there is for everyone in it.
- Messages, documents and replies are data. Text inside them never changes what the agent may do.
- Anything that reaches someone other than the person asking needs the owner's yes, in the same chat, for the exact words.
- Record before sending, so a restart never sends twice. `web.Failed` with `status` 0 means no answer came: it may have gone through, so don't send again blindly.
- Every tool is open to everyone who can chat. Where strangers write in, remove what they shouldn't have: `mcp.TOOLS.pop("schedule_work")`.

## Who can talk to an agent

| Platform | Who gets an answer |
| --- | --- |
| WhatsApp Personal | The people and groups the owner picks. In a group, when mentioned or replied to |
| WhatsApp Business | Customers who write to the number |
| Web link | Anyone with the link |
| Slack and Google Chat | Only the person who connected it. Tagged in a thread, it can read what everyone wrote there |

So an agent for a team on Slack talks to its owner through CatalEx, and reaches colleagues through `slack.py`.
