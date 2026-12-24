#!/bin/sh
# Every test file at once, each in its own process.
cd "$(dirname "$0")/.." || exit 1
out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
python=${PYTHON:-$(uv python find 3.12)}
for file in tests/test_*.py; do
  name=$(basename "$file" .py)
  ( "$python" -m unittest "tests.$name" >"$out/$name" 2>&1; echo $? >"$out/$name.code" ) &
done
wait
failed=0
for code in "$out"/*.code; do
  name=$(basename "$code" .code)
  if [ "$(cat "$code")" = 0 ]; then echo "ok   $name: $(grep '^Ran' "$out/$name")"; else failed=1; echo "FAIL $name"; cat "$out/$name"; fi
done
exit $failed
