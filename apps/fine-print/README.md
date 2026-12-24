# Fine Print

Send a contract, a lease or a policy. It explains what you're agreeing to and what to push back on. For anyone about to sign something.

Forward the document. You get what you're agreeing to in plain words, the clauses that could cost you with their exact wording, and what to ask for before you sign.

## Things to say

- "what am I agreeing to?" (attach the lease)
- "how do I get out of this, and what does it cost?"
- "write a polite email asking them to change clause 9"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/fine-print/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- fine-print
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **WhatsApp**: you can forward the PDF the moment it arrives. It also works on every other platform in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Reads documents you send. No internet and no notes.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- Not a lawyer, and it doesn't know every country's rules. For big or unusual agreements, see one.
- Documents you send stay in its folder on your Mac until CatalEx clears them.

## Make it yours

Installed, it lives in `~/catalex-agents/fine-print`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh fine-print --update`, which keeps a backup of your file.
