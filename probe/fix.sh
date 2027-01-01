#!/usr/bin/env bash
# The checks all.sh did not exercise, each from a clean HOME, tmux directory and
# daemon, on the marvel Homebrew installs today; Enter is also run on the build
# the page names. CI only, stand-ins for claude and codex, no model call.
set -uo pipefail

[[ "${GITHUB_ACTIONS:-}" == "true" ]] || { echo "runs in CI only" >&2; exit 1; }

pages=4fff02f5ad110af8e4a0fa60d660a0d79513757f
top=$(mktemp -d /tmp/pf.XXXXXX)
say() { printf '\n===== %s\n' "$*"; }
host=$(hostname)
redact() { sed "s/$host/<this computer>/g"; }

command -v zsh >/dev/null || { sudo apt-get update -qq && sudo apt-get install -y -qq zsh; }
git fetch -q --depth 1 origin "$pages" || exit 1
block() {
  git show "$pages:src/content/docs/$1.mdx" | awk -v want="$2" '
    /^```/ { if (p) { if (index(b, want)) { printf "%s", b; exit } p = 0 } else { p = 1; b = "" } next }
    p { b = b $0 "\n" }'
}
line() { block "$1" "$2" | grep -F -- "$2" | head -1; }

export PATH="/home/linuxbrew/.linuxbrew/bin:$PATH" HOMEBREW_NO_AUTO_UPDATE=1
block one-screen 'brew install tmux' >"$top/brew.sh"
bash -eo pipefail "$top/brew.sh" >"$top/brew.log" 2>&1 || { cat "$top/brew.log"; exit 1; }
prefix=$(brew --prefix)
version=$("$prefix/bin/marvel" version | head -1)
echo "installed today: $version"

rel=https://github.com/ArcavenAE/marvel/releases/download
mkdir -p "$top/today" "$top/named"
stamp=${version#*alpha.}
stamp=${stamp%% *}
curl -fsSL --retry 3 -o "$top/today/marvel-simulator" "$rel/alpha-$(tr . - <<<"$stamp")/marvel-simulator-linux-amd64" || exit 1
ln -s "$prefix/bin/marvel" "$top/today/marvel"
curl -fsSL --retry 3 -o "$top/named/marvel" "$rel/alpha-20270101-024151-b4e8da9/marvel-linux-amd64" || exit 1
echo "ab20d6da69f60266979300c39d84acd36f1aeb343f1d9fc2ec04047046007e8a  $top/named/marvel" | sha256sum -c - || exit 1
for d in today named; do
  printf '#!/bin/sh\necho "stand-in for claude"\nexec sleep 600\n' >"$top/$d/claude"
  printf '#!/bin/sh\necho "stand-in for codex"\nexec sleep 600\n' >"$top/$d/codex"
  chmod 755 "$top/$d/claude" "$top/$d/codex"
done
chmod 755 "$top/today/marvel-simulator" "$top/named/marvel"

e() { env -i HOME="$root/h" PATH="$bin:$prefix/bin:/usr/bin:/bin" TMPDIR="$root/t" TMUX_TMPDIR="$root/x" TERM=xterm-256color LANG=C.UTF-8 SHELL=/bin/zsh "$@"; }
reader() { e "$prefix/bin/tmux" -L reader "$@"; }
type_() { reader send-keys -t w -l -- "$1"; }
key() { reader send-keys -t w "$1"; sleep "${2:-2}"; }
send() { type_ "$1"; key Enter "$2"; }
show() { seen=$(reader capture-pane -p -t w | redact); printf '%s\n' "--- $1" "$seen" | sed '/^$/d'; }
result() { if grep -qE -- "$2" <<<"$seen"; then echo "SEEN: $1"; else echo "NOT SEEN: $1"; fi; }

# A clean state on build $1 (today or named): new directories, window and daemon.
fresh() {
  bin="$top/$1"
  root=$(mktemp -d "$top/s.XXXXXX")
  w="$root/w"
  mkdir -p "$root/h" "$root/t" "$root/x" "$w"
  : >"$root/h/.zshrc"
  block one-screen 'name = "demo-desk"' >"$w/marvel-demo.toml"
  block keep-working 'name = "my-accounts"' >"$w/my-accounts.toml"
  sed -i 's/^name = "desk"$/name = "accounts"/' "$w/my-accounts.toml"
  reader -f /dev/null new-session -d -s w -x 120 -y 30 -c "$w" zsh -f
  sleep 1
  send 'unset TMUX TMUX_PANE' 1
  send "$(line one-screen 'marvel daemon')" 4
  send 'marvel version | head -1' 2
  show "build in this section"
}
done_() { reader kill-server; e marvel stop --teardown >/dev/null 2>&1; sleep 4; }
demo() {
  send "clear; $(line one-screen 'marvel work marvel-demo.toml')" 7
  send clear 1
}
watch_() { send "$(line one-screen 'marvel get sessions -w')" 5; }

for build in today named; do
  say "Enter alone, then Down and Enter, from a fresh list ($build)"
  fresh "$build"
  demo
  watch_
  key Enter 4
  show "Enter alone"
  result "Enter alone answers nothing selected" 'nothing selected'
  result "Enter alone opened an agent" '\[marvel-'
  done_
  fresh "$build"
  demo
  watch_
  key Down 1
  key Enter 4
  show "Down, Enter"
  result "an agent opened" '\[marvel-'
  done_
done

say "exit in the shell agent"
fresh today
demo
watch_
key Down 1
key Enter 4
show "inside the shell agent"
send exit 5
show "after exit"
send 'echo "still a shell $((6*7))"' 3
show "typing in it"
result "an ordinary shell answers" 'still a shell 42'
key C-b 1
key d 5
show "back at the list"
result "crashed (exit 0)" 'desk-shell-g1-0 +crashed \(exit 0\)'
done_

say "the backend mismatch mark"
fresh today
printf '%s\n' '[workspace]' 'name = "demo-desk"' '' '[[team]]' 'name = "desk"' '' '  [[team.role]]' '  name = "helper"' \
  '  replicas = 1' '  [team.role.runtime]' '  image = "claude"' '  command = "claude"' \
  '  backend = "default"' '  env = { CLAUDE_CODE_USE_BEDROCK = "1" }' >"$w/mismatch.toml"
send 'clear; marvel work mismatch.toml' 7
send 'clear; marvel get sessions --columns name,state,health,backend' 3
show "list"
result "marked in the list" 'bedrock!default'
send 'clear; marvel backend verify' 4
show "verify"
result "named by backend verify" 'declared default but the spawn environment resolves to bedrock'
done_

say "the quiet mark"
fresh today
printf '%s\n' 'function on_tick(pct, tick)' '  if tick >= 10 then' '    local t = os.time()' \
  '    while os.time() - t < 150 do end' '  end' 'end' >"$w/freeze.lua"
sim() { printf '\n  [[team.role]]\n  name = "%s"\n  replicas = 1\n  activity_timeout = "10s"\n  [team.role.runtime]\n  image = "simulator"\n  command = "marvel-simulator"\n  args = ["--tick", "1000"%s]\n' "$1" "$2"; }
{
  printf '[workspace]\nname = "demo-desk"\n\n[[team]]\nname = "desk"\n'
  sim writer ""
  sim tester ", \"--script\", \"$w/freeze.lua\""
  printf '\n  [[team.role]]\n  name = "plain"\n  replicas = 1\n  activity_timeout = "10s"\n  [team.role.runtime]\n  command = "sh"\n  args = ["-c", "sleep 600"]\n'
} >"$w/stall.toml"
send 'clear; marvel work stall.toml' 36
send 'clear; marvel get sessions --columns name,state,health' 3
show "list"
result "the quiet agent is marked" 'desk-tester-g1-0 .*\(stalled\)'
result "the reporting agent is marked (should not be)" 'desk-writer-g1-0 .*stalled'
result "the plain program is marked (should not be)" 'desk-plain-g1-0 .*stalled'
done_

say "door two with the demo from door one still running"
fresh today
demo
send "clear; $(line keep-working 'marvel work my-accounts.toml')" 8
show "work my-accounts.toml"
result "refused: team desk already applied" 'already applied'
send 'clear; marvel get sessions --columns name,state,health,backend' 3
show "list"
result "the four agents are listed beside the demo" 'accounts-codex-g1-0 +running'
result "the demo is still listed" 'desk-writer-g1-0 +running'
done_

say "door two after the page's Remove the demo step"
fresh today
demo
send "clear; $(line one-screen 'marvel delete workspace demo-desk')" 8
show "remove the demo"
send "clear; $(line keep-working 'marvel work my-accounts.toml')" 8
show "work my-accounts.toml"
result "refused: team desk already applied" 'already applied'
send 'clear; marvel get sessions --columns name,state,health,backend' 3
show "list"
result "the four agents are listed" 'accounts-codex-g1-0 +running'
done_

say "how wide before -w shows more than name, state, health"
fresh today
demo
watch_
header() { reader resize-window -t w -x "$1" -y 30; sleep 3; seen=$(reader capture-pane -p -t w | redact); grep -m1 'AGENT NAME' <<<"$seen"; }
count() { header "$1" | awk -F'  +' '{print NF}'; }
for width in 80 100 120 180 200 240; do
  h=$(header "$width")
  echo "width $width header: $h"
done
for ((x = 181; x <= 240; x++)); do
  n=$(count "$x")
  if ((n > 3)); then echo "FIRST WIDTH with a fourth column: $x"; header "$x"; break; fi
done
done_
say done
