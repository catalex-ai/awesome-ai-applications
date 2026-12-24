# Meal Planner

Decides what's for dinner from what you have, plans the week and writes the shopping list. For households tired of the question.

Send what's in the fridge, in words or a photo, and get one dinner you'd actually cook. Ask for a week and you get a plan that reuses ingredients, plus the shopping list by aisle.

## Things to say

- "eggs, spinach, 20 minutes, go"
- "plan 5 dinners, one vegetarian kid, cheap"
- "shopping list please"
- "no more mushrooms, ever"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/meal-planner/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- meal-planner
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **WhatsApp**: you can ask from the kitchen or the shop, and send a photo of the fridge. It also works on every other platform in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Searches the web for recipes.
- Keeps your household's tastes and plans in its own folder on your Mac.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- Always check labels yourself for allergies.
- Not a dietitian: no medical diets.
- Each person gets their own notes, under a long random name it can't look up. It's also told never to share them.
  That is good protection, not a guarantee: connect it for people you trust.

## Make it yours

Installed, it lives in `~/catalex-agents/meal-planner`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh meal-planner --update`, which keeps a backup of your file.
