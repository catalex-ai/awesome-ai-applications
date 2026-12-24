#!/bin/sh
# Put one of these apps on CatalEx, so you can reach it from WhatsApp, Slack,
# Google Chat, a web link or the CatalEx app. Safe to run again.
#
#   ./connect.sh trip-planner                  # asks before it allows anything
#   ./connect.sh trip-planner --allow          # you have already agreed
#   ./connect.sh code-reviewer --repo ~/code/shop
#   ./connect.sh --folder ~/drive-detox --name "Drive Detox" --tools Read,Glob,Grep --terminal --allow
#
#   --platform whatsapp|slack|googlechat|share|app   skip the platform question
#   --repo DIR         the git repository a coding agent works on
#   --test CMD         how Repo Engineer runs that repository's tests
#   --add-folder DIR   one more folder the agent may read (repeatable)
#   --name NAME        what people see the agent called
#   --to DIR           where to install (default ~/catalex-agents/APP)
#   --update           replace the app's own files with the newest ones; notes stay
#
# Exit code 3 means it is waiting for a decision, printed on the last lines.
set -eu

SOURCE_URL="${APPS_TARBALL:-https://github.com/catalex-ai/awesome-ai-applications/archive/refs/heads/main.tar.gz}"
GUIDE="https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md"
export PATH="$HOME/.local/bin:$PATH"

app="" folder="" name="" tools="" terminal=off allow=no platform="" repo="" test_command="" to="" update=no extra=""
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

say() { printf '%s\n' "$*"; }
fail() { printf '%s\n' "$*" >&2; exit 1; }
waiting() { say ""; say "Waiting for you: $*"; exit 3; }
can_ask() { [ -t 1 ] && ( : </dev/tty ) 2>/dev/null; }
ask() { printf '%s ' "$1" >/dev/tty; IFS= read -r answer </dev/tty || answer=""; }
# field FILE PATH: one value from a JSON file; empty when it isn't there
field() { plutil -extract "$2" raw -o - "$1" 2>/dev/null || true; }
absolute() { [ -d "$1" ] || fail "There is no folder at $1."; (cd "$1" && pwd -P); }

while [ $# -gt 0 ]; do
  case "$1" in
    --allow) allow=yes ;; --update) update=yes ;; --terminal) terminal=on ;;
    --folder|--name|--tools|--platform|--repo|--test|--to|--add-folder)
      [ $# -ge 2 ] || fail "$1 needs a value."
      case "$1" in
        --folder) folder=$(absolute "$2") ;; --name) name=$2 ;; --tools) tools=$2 ;;
        --platform) platform=$2 ;; --repo) repo=$(absolute "$2") ;; --test) test_command=$2 ;;
        --to) to=$2 ;; --add-folder) extra="$extra$(absolute "$2")
" ;;
      esac; shift ;;
    -h|--help) sed -n '2,/^set -eu/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
    -*) fail "Unknown option $1. Try --help." ;;
    *) [ -z "$app" ] || fail "One app at a time, please."; app=$1 ;;
  esac
  shift
done
[ -n "$app$folder" ] || fail "Which app? For example: ./connect.sh trip-planner"
case "$platform" in ""|whatsapp|slack|googlechat|share|app) ;; *) fail "Platforms: whatsapp, slack, googlechat, share, app." ;; esac
[ "$(uname -s)-$(uname -m)" = "Darwin-arm64" ] || [ -n "${CONNECT_ANY_COMPUTER:-}" ] || fail "CatalEx needs a Mac with an Apple chip."
command -v claude >/dev/null 2>&1 || fail "Install Claude Code first: https://claude.com/claude-code. Then run this again."

# 1. Find the app and what it needs.
needs="use the tools you named" try="In one line, what can you do?" recommended=app needs_repo=no model="" kit=no clock=no
if [ -n "$app" ]; then
  case "$app" in *[!a-z0-9-]*) fail "App names look like trip-planner." ;; esac
  here=$(cd "$(dirname "$0")" 2>/dev/null && pwd -P || pwd -P)
  if [ ! -f "$here/connect.sh" ] || [ ! -d "$here/apps" ]; then
    say "Downloading..."
    curl -fsSL "$SOURCE_URL" -o "$tmp/apps.tar.gz" || fail "The download failed. Check the internet connection and run this again."
    mkdir "$tmp/src" && tar -xzf "$tmp/apps.tar.gz" -C "$tmp/src" --strip-components 1
    here="$tmp/src"
  fi
  package="$here/apps/$app"
  [ -f "$package/agent/app.conf" ] || fail "No connectable app called $app. Available: $(cd "$here/apps" && ls -d */agent/app.conf | sed 's|/.*||' | tr '\n' ' ')"
  conf() { sed -n "s/^$1=//p" "$package/agent/app.conf"; }
  [ -n "$name" ] || name=$(conf NAME)
  tools=$(conf TOOLS); terminal=$(conf TERMINAL); needs=$(conf NEEDS); try=$(conf TRY)
  recommended=$(conf PLATFORM); needs_repo=$(conf REPO); model=$(conf MODEL); kit=$(conf KIT); clock=$(conf CLOCK)
  folder="${to:-$HOME/catalex-agents/$app}"
  if [ "$needs_repo" = yes ]; then
    [ -n "$repo" ] || [ -f "$folder/repo.json" ] || waiting "which git repository should $name work on? Run this again with --repo /path/to/it."
    [ -z "$repo" ] || git -C "$repo" rev-parse --git-dir >/dev/null 2>&1 || fail "$repo isn't a git repository."
  fi
fi
[ -n "$name" ] || fail "Give the agent a name with --name."

# 2. Say what it will be able to do, and get a yes.
say ""
say "$name will be able to: $needs."
[ -z "$repo" ] || say "Repository: $repo"
[ -z "$extra" ] || printf '%s' "$extra" | sed 's/^/It may also read: /'
say "Anything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages."
if [ "$allow" = no ]; then
  can_ask || waiting "is that OK? If yes, run this again with --allow."
  ask "OK to set it up? [y/N]"
  case "$answer" in y|Y|yes|Yes) ;; *) say "Nothing was changed."; exit 0 ;; esac
fi

# 3. Put the app's files in place. People's notes are never touched.
if [ -n "$app" ]; then
  mkdir -p "$folder"; folder=$(absolute "$folder")
  if [ ! -f "$folder/CLAUDE.md" ] || [ "$update" = yes ]; then
    [ ! -f "$folder/CLAUDE.md" ] || cp "$folder/CLAUDE.md" "$folder/CLAUDE.md.backup-$(date +%Y%m%d-%H%M%S)"
    cp -R "$package/agent/." "$folder/"
    rm -f "$folder/app.conf"
    [ ! -f "$package/agent/include" ] || { while IFS= read -r file; do cp "$package/$file" "$folder/"; done <"$package/agent/include"; rm -f "$folder/include"; }
  fi
  if [ "$kit" = yes ] && { [ ! -d "$folder/kit" ] || [ "$update" = yes ]; }; then
    rm -rf "$folder/kit"; cp -R "$here/kit" "$folder/kit"
  fi
  if [ -n "$repo" ]; then
    python3 "$folder/repo.py" setup "$repo" "$test_command" || fail "Couldn't set up the repository."
  fi
  if [ "$needs_repo" = yes ]; then
    extra="$extra$(field "$folder/repo.json" source)
"
  fi
fi

# 4. CatalEx itself.
if ! command -v catalex >/dev/null 2>&1; then
  say "Installing CatalEx..."
  curl -fsSL https://downloads.catalex.co/install/catalex.sh | sh -s -- --no-launch || fail "CatalEx didn't install. Run this again, or see https://docs.catalex.co/troubleshooting"
fi
catalex account status --json >"$tmp/account" 2>/dev/null || true
catalex status --json >"$tmp/status" 2>/dev/null || true
if [ "$(field "$tmp/account" data.state)" != active ] || [ "$(field "$tmp/status" data.configured)" != true ]; then
  say "A CatalEx sign-in page is opening in your browser. Sign in with Google there."
  catalex setup --preset cloud --native-providers claude --start --no-launch || fail "CatalEx isn't signed in yet. Run this again to continue."
fi

# 5. Add the agent. Folder isolation keeps your own connected accounts away from it.
catalex agents onboard --folder "$folder" --name "$name" --agent claude --isolation folder --apply --json >"$tmp/agent" 2>"$tmp/error" || true
[ "$(field "$tmp/agent" state)" = onboarded ] || { cat "$tmp/agent" "$tmp/error" >&2; fail "CatalEx couldn't add the agent; the reason is above."; }
agent=$(field "$tmp/agent" data.agent.id)
channel=$(field "$tmp/agent" data.agent.native_chat_channel)

# Never "ask": in a chat with a friend or customer nobody is there to answer.
set -- --approval-mode deny --terminal-access "$terminal" --sandbox on --command-internet off
[ -z "$tools" ] || set -- "$@" --builtin-tool-on "$tools"
while IFS= read -r dir; do [ -z "$dir" ] || set -- "$@" --add-folder "$dir"; done <<EOF
$extra
EOF
catalex agents tools --agent "$agent" --discover >/dev/null 2>&1 || true
catalex agents tools --agent "$agent" "$@" --json >"$tmp/tools" 2>&1 || { cat "$tmp/tools" >&2; fail "CatalEx couldn't save what the agent may do."; }

[ -z "$model" ] || catalex agents edit "$agent" --model "$model" >/dev/null 2>&1 || say "Note: $model isn't available here, so it uses your default model."

if [ "$kit" = yes ]; then
  mkdir -p "$folder/data"; chmod 700 "$folder/data"
  printf '{"id":"%s","channel":"%s"}\n' "$agent" "$channel" >"$folder/data/agent.json"
fi
if [ "$clock" = yes ]; then
  catalex agents edit "$agent" --proactive-send on >/dev/null || fail "CatalEx couldn't let $name send reminders."
  python3 "$folder/kit/clock.py" install || fail "The scheduler for reminders didn't start."
fi

# CatalEx ignores the alarm signal, so end it from outside when time is up.
limited() { perl -e '$t = shift; $p = fork // die; if (!$p) { exec @ARGV; exit 127 } $SIG{ALRM} = sub { kill "TERM", $p; sleep 2; kill "KILL", $p }; alarm $t; waitpid $p, 0; exit($? & 127 ? 124 : $? >> 8)' "$@"; }

# 6. One real reply.
say "Checking that it answers..."
catalex chats create --channel "$channel" --name "Setup check" --json >"$tmp/chat"
printf '%s\n' "$try" | limited "${CONNECT_WAIT:-120}" catalex chats send "$(field "$tmp/chat" data.id)" --wait >"$tmp/reply" 2>&1 || true
grep -q '^Reply message:' "$tmp/reply" || { tail -5 "$tmp/reply" >&2; fail "$name was added but didn't answer. Run: catalex doctor"; }
say ""
say "You:   $try"
sed -n '/^Reply message:/,/^Turn completed/p' "$tmp/reply" | sed '/^Turn completed/d; s/^Reply message:/Agent:/'
say ""
say "$name is ready in the CatalEx app."
say "Agent ID: $agent"
say "Folder: $folder"
if [ "$kit" = yes ]; then
  say "Owner code: $(python3 "$folder/kit/clock.py" owner-code)"
  say "Send it to $name once, from your own chat with it, so it knows you're the owner. Keep it private."
  say "For another chat later, get a new code: python3 $folder/kit/clock.py owner-code"
  [ ! -f "$folder/slack.json" ] || say "To work with your team on Slack: python3 $folder/kit/slack.py setup"
  [ ! -f "$folder/google.json" ] || say "To connect Google: python3 $folder/kit/google.py setup KEY.json"
fi

# 7. Where people reach it.
mark() { [ "$recommended" = "$1" ] && printf ' (recommended)' || true; }
if [ -z "$platform" ]; then
  say ""
  say "Do you want to connect it to a platform?"
  say "  1. WhatsApp$(mark whatsapp): your own number answers. You scan one code. Experimental."
  say "  2. Slack$(mark slack): you message it or tag it in a channel. It answers only you."
  say "  3. Google Chat$(mark googlechat): the same, on Google Workspace. It answers only you."
  say "  4. Web link$(mark share): anyone with the link can chat with it in a browser."
  say "  5. Only the CatalEx app$(mark app): just you."
  can_ask || waiting "which one? Follow $GUIDE for the one they pick."
  ask "Pick a number [5]:"
  case "$answer" in 1) platform=whatsapp ;; 2) platform=slack ;; 3) platform=googlechat ;; 4) platform=share ;; *) platform=app ;; esac
fi

case "$platform" in
  share)
    say "Anyone with this link can use $name:"
    catalex channels add --agent "$agent" --type share_link ;;
  whatsapp)
    catalex accounts list --json >"$tmp/accounts" 2>/dev/null || true
    if grep -q '"whatsapp_personal"' "$tmp/accounts"; then
      say "You already have a WhatsApp number in CatalEx. Pick which chats $name answers in the app:"
      say "Settings on its tile, Channels, Add channel, WhatsApp Personal."
    else
      say "This links CatalEx to your WhatsApp like WhatsApp Web. It isn't an official WhatsApp"
      say "integration, and WhatsApp may limit or block a number that uses one."
      can_ask || waiting "is that OK? If yes, follow the WhatsApp steps in $GUIDE."
      ask "Link your number? [y/N]"
      case "$answer" in
        y|Y|yes|Yes)
          catalex channels add --agent "$agent" --type whatsapp_personal --new >"$tmp/new" 2>&1 || { cat "$tmp/new" >&2; exit 1; }
          account=$(grep -oE 'destinations setup [A-Za-z0-9_-]+' "$tmp/new" | head -1 | sed 's/.* //')
          [ -n "$account" ] || { cat "$tmp/new" >&2; fail "CatalEx didn't return the new account."; }
          catalex destinations setup "$account" --whatsapp_personal --action prepare --value risk_acknowledged=true
          catalex destinations setup "$account" --whatsapp_personal --action link </dev/tty
          say "Linked. Message yourself on WhatsApp to try it, then choose who else it answers in the app." ;;
        *) say "Skipped. You can add it later from the CatalEx app." ;;
      esac
    fi ;;
  slack|googlechat)
    say "In the CatalEx app: Settings on its tile, Channels, Add channel. The app walks you through it."
    say "Or tell Claude Code: read $GUIDE and connect $name." ;;
esac
if can_ask; then catalex open; fi
