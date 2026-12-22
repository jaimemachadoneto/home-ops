#!/bin/sh
# Runs resources/profiles.sh with a fake `hermes` and temporary directories,
# then checks the SOUL.md that it writes for each profile.
# Usage: sh tests/hermes-profiles/soul-test.sh (from the root of the repository).
set -eu
app=kubernetes/apps/ai/hermes/app
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin" "$tmp/etc-hermes" "$tmp/home" "$tmp/bundled/claude-subscription-directsdk"
cp "$app"/resources/personas/*.md "$tmp/"
touch "$tmp/etc-hermes/task-tiers-plugin.yaml" "$tmp/etc-hermes/task-tiers.py" \
  "$tmp/etc-hermes/memini-plugin.yaml" "$tmp/etc-hermes/memini.py"
# The fake hermes: `profile create NAME` makes the home, each other command succeeds.
cat > "$tmp/bin/hermes" <<'FAKE'
#!/bin/sh
if [ "$1" = profile ] && [ "$2" = create ]; then mkdir -p "$HERMES_HOME/profiles/$3"; fi
exit 0
FAKE
chmod +x "$tmp/bin/hermes"
sed -e "s|/etc/hermes-personas|$tmp|g" -e "s|/etc/hermes/|$tmp/etc-hermes/|g" \
  "$app/resources/profiles.sh" > "$tmp/profiles.sh"
PATH="$tmp/bin:$PATH" HERMES_HOME="$tmp/home" HERMES_BUNDLED_PLUGINS="$tmp/bundled" \
  sh "$tmp/profiles.sh" > "$tmp/out.log" 2>&1 || { cat "$tmp/out.log"; echo "FAIL: profiles.sh exited non-zero"; exit 1; }

fail=0
soul() { if [ "$1" = default ]; then echo "$tmp/home/SOUL.md"; else echo "$tmp/home/profiles/$1/SOUL.md"; fi; }
rule='nix shell nixpkgs#'
for p in default infra dev; do
  if grep -qF "$rule" "$(soul "$p")"; then echo "PASS $p has the tools rule"; else echo "FAIL $p has no tools rule"; fail=1; fi
done
for p in personal research web house kid; do
  if grep -qF "$rule" "$(soul "$p")"; then echo "FAIL $p has the tools rule but no terminal"; fail=1; else echo "PASS $p has no tools rule"; fi
done
# The ConfigMap must ship each part that profiles.sh reads.
for part in "$app"/resources/personas/*.md; do
  grep -qF "./resources/personas/$(basename "$part")" "$app/kustomization.yaml" \
    || { echo "FAIL $(basename "$part") is not in the ConfigMap hermes-personas"; fail=1; }
done
exit $fail
