#!/bin/sh
# Install Appointments, powered by CatalEx, and set it up.
#
#   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/appointments/install.sh | sh
#
# Words after "sh -s --" go to "appointments setup". --no-setup only installs.
# APPOINTMENTS_REF installs another branch; APPOINTMENTS_SOURCE a local folder.
# Running it again updates the program and keeps your data.
set -eu

home="${APPOINTMENTS_HOME:-$HOME/.appointments}"
bin="${APPOINTMENTS_BIN:-$HOME/.local/bin}"
repo="${APPOINTMENTS_REPO:-catalex-ai/awesome-ai-applications}"
ref="${APPOINTMENTS_REF:-main}"

fail() { echo "$1" >&2; exit 1; }

[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || fail "Appointments needs a Mac with an Apple chip (M1 or newer)."
[ "$(id -u)" != 0 ] || fail "Run this without sudo."

umask 077
mkdir -p "$home" "$bin"
work="$(mktemp -d "$home/.install.XXXXXX")"
trap 'rm -rf "$work"' EXIT
trap 'exit 130' INT TERM

echo "Installing Appointments…"
if [ -n "${APPOINTMENTS_SOURCE:-}" ]; then
	source="$APPOINTMENTS_SOURCE"
else
	curl -fsSL "https://codeload.github.com/$repo/tar.gz/$ref" -o "$work/app.tar.gz" || fail "I couldn't download Appointments. Check your internet connection and run this again."
	mkdir "$work/download"
	tar -xzf "$work/app.tar.gz" -C "$work/download"
	source="$(echo "$work"/download/*/apps/appointments)"
fi
[ -f "$source/main.py" ] || fail "The download isn't complete. Run this again."

# Its own Python, so nothing on this Mac matters or changes.
uv="$(command -v uv || true)"
if [ -z "$uv" ]; then
	uv="$home/tools/uv"
	if [ ! -x "$uv" ]; then
		curl -fsSL https://astral.sh/uv/install.sh -o "$work/uv.sh" || fail "I couldn't download the Python installer. Run this again."
		UV_UNMANAGED_INSTALL="$home/tools" sh "$work/uv.sh" >/dev/null 2>&1 || fail "I couldn't install Python. Run this again."
	fi
fi
UV_PYTHON_INSTALL_DIR="$home/python" "$uv" python install --quiet --no-bin 3.12 2>"$work/python.log" || { cat "$work/python.log" >&2; fail "I couldn't install Python. Run this again."; }
python="$(UV_PYTHON_INSTALL_DIR="$home/python" "$uv" python find --managed-python 3.12)"

mkdir "$work/new"
for part in main.py server.py appointments agents web LICENSE; do
	[ ! -e "$source/$part" ] || cp -R "$source/$part" "$work/new/"
done
find "$work/new" -name __pycache__ -prune -exec rm -rf {} +
# The agents are started by this name, which stays the same when Python is updated.
ln -sfn "$python" "$home/python3"
python="$home/python3"
"$python" "$work/new/main.py" --version >/dev/null || fail "The new version doesn't start, so nothing was changed."
if [ -d "$home/app" ]; then mv "$home/app" "$work/old"; fi
mv "$work/new" "$home/app"

quote() { printf "'%s'" "$(printf %s "$1" | sed "s/'/'\\\\''/g")"; }
{
	echo '#!/bin/sh'
	[ "$home" = "$HOME/.appointments" ] || echo "export APPOINTMENTS_HOME=$(quote "$home")"
	echo "PATH=\"\$HOME/.local/bin:\$PATH\" exec $(quote "$python") $(quote "$home/app/main.py") \"\$@\""
} >"$work/command"
chmod 755 "$work/command"
mv "$work/command" "$bin/appointments"

case ":$PATH:" in
*":$bin:"*) ;;
*)
	profile="$HOME/.zprofile"
	[ "$bin" != "$HOME/.local/bin" ] || grep -qs '\.local/bin' "$profile" "$HOME/.zshrc" 2>/dev/null || printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >>"$profile"
	echo "In terminals that are already open, use $bin/appointments."
	;;
esac

[ "${1:-}" != --no-setup ] || { echo "Installed. Set it up with: appointments"; exit 0; }
rm -rf "$work"
trap - EXIT
exec "$bin/appointments" setup "$@"
