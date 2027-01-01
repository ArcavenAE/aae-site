#!/usr/bin/env bash
# Every command the two door pages show, on the marvel Homebrew installs today,
# with the behavior each page claims for it. CI only. Marvel gets a scratch HOME
# and tmux directory; claude and codex are stand-ins. No sign-in, no model call.
# The Homebrew lines run under the runner's own HOME.
set -uo pipefail

[[ "${GITHUB_ACTIONS:-}" == "true" ]] || { echo "runs in CI only" >&2; exit 1; }

pages=4fff02f5ad110af8e4a0fa60d660a0d79513757f
root=$(mktemp -d /tmp/pa.XXXXXX)
bin="$root/bin"
w="$root/w"
mkdir -p "$bin" "$root/h" "$root/t" "$root/x" "$w"
fails=0
say() { printf '\n===== %s\n' "$*"; }
host=$(hostname)
redact() { sed "s/$host/<this computer>/g"; }
ok() { echo "PASS $*"; }
no() { echo "FAIL $*"; fails=$((fails + 1)); }

command -v zsh >/dev/null || { sudo apt-get update -qq && sudo apt-get install -y -qq zsh; }
git fetch -q --depth 1 origin "$pages" || exit 1
block() {
  git show "$pages:src/content/docs/$1.mdx" | awk -v want="$2" '
    /^```/ { if (p) { if (index(b, want)) { printf "%s", b; exit } p = 0 } else { p = 1; b = "" } next }
    p { b = b $0 "\n" }'
}
line() { block "$1" "$2" | grep -F -- "$2" | head -1; }

say "Homebrew lines, page order"
export PATH="/home/linuxbrew/.linuxbrew/bin:$PATH" HOMEBREW_NO_AUTO_UPDATE=1
brew list --versions tmux && { echo "tmux already from Homebrew"; exit 1; }
block one-screen 'brew install tmux' >"$root/brew.sh"
cat "$root/brew.sh"
bash -eo pipefail "$root/brew.sh" >"$root/brew.log" 2>&1 || { cat "$root/brew.log"; exit 1; }
ok "brew lines"
brew list --versions tmux marvel
prefix=$(brew --prefix)
version=$("$prefix/bin/marvel" version | head -1)
echo "installed: $version"
if [[ $version != *0.1.0-alpha.20270101.065539.2e4549c* ]]; then
  echo "NOTE: not the 065539.2e4549c build"
fi

stamp=${version#*alpha.}
stamp=${stamp%% *}
tag="alpha-$(tr . - <<<"$stamp")"
base="https://github.com/ArcavenAE/marvel/releases/download/$tag"
curl -fsSL --retry 3 -o "$bin/marvel-simulator" "$base/marvel-simulator-linux-amd64" || exit 1
if [[ $tag == alpha-20270101-065539-2e4549c ]]; then
  echo "2b14bf0f1d3a5dc0c4248aa2073db11c2df7131000a4a57f41b0b8a4e1b25c96  $bin/marvel-simulator" | sha256sum -c - || exit 1
fi
printf '#!/bin/sh\necho "stand-in for claude"\nexec sleep 600\n' >"$bin/claude"
printf '#!/bin/sh\necho "stand-in for codex"\nexec sleep 600\n' >"$bin/codex"
chmod 755 "$bin"/*

block one-screen 'name = "demo-desk"' >"$w/marvel-demo.toml"
block one-screen 'name = "my-agents"' >"$w/my-agent.toml"
block keep-working 'name = "my-accounts"' >"$w/my-accounts.toml"

e() { env -i HOME="$root/h" PATH="$bin:$prefix/bin:/usr/bin:/bin" TMPDIR="$root/t" TMUX_TMPDIR="$root/x" TERM=xterm-256color LANG=C.UTF-8 SHELL=/bin/zsh "$@"; }
m() { (cd "$w" && e marvel "$@"); }
reader() { e "$prefix/bin/tmux" -L reader "$@"; }
open_window() { reader -f /dev/null new-session -d -s w -x "${1:-120}" -y 30 -c "$w" zsh -f; sleep 1; send 'unset TMUX TMUX_PANE' 1; }
type_() { reader send-keys -t w -l -- "$1"; }
key() { reader send-keys -t w "$1"; sleep "${2:-2}"; }
send() { type_ "$1"; key Enter "$2"; }
shot() { reader capture-pane -p -t w | redact; }
show() { seen=$(shot); printf '%s\n' "--- $1" "$seen" | sed '/^$/d'; }
has() { grep -qE -- "$2" <<<"$seen" && ok "$1" || no "$1"; }
hasnt() { grep -qE -- "$2" <<<"$seen" && no "$1" || ok "$1"; }

say "start Marvel, then a second one"
open_window
send "$(line one-screen 'marvel daemon')" 4
send 'clear; marvel daemon; echo "second rc=$?"' 6
show "a second daemon"
has "a second daemon is refused" 'second rc=[1-9]'
grep -q 'second rc=' <<<"$seen" || key C-c 3

say "the demo"
send "clear; $(line one-screen 'marvel work marvel-demo.toml')" 7
send clear 1
send "$(line one-screen 'marvel get sessions -w')" 5
show "marvel get sessions -w"
has "the view opens" 'q:quit'
has "writer listed" 'desk-writer-g1-0'
has "tester listed" 'desk-tester-g1-0'
has "shell listed" 'desk-shell-g1-0'
has "more columns than name, state, health" 'AGENT NAME +STATE +HEALTH +[A-Z]'
key Down 1
key Enter 4
show "Down, Enter"
has "Enter opens an agent" 'tester working'
key C-b 1
key d 4
show "Ctrl-B d"
has "back at the list" 'q:quit'
has "the agent keeps running" 'desk-tester-g1-0 .*running'
key q 3
send 'clear; echo "closed rc=$?"; marvel get sessions --columns name,state,health' 3
show "after q"
has "q closes the list" '^closed rc=0'
has "nothing stopped" 'desk-writer-g1-0 +running'

say "exit in the shell agent"
send "clear; $(line one-screen 'marvel get sessions -w')" 5
key Enter 4
show "inside the shell agent"
send exit 5
show "after exit"
send 'echo "still a shell $((6*7))"' 3
show "typing in it"
has "an ordinary shell is there" 'still a shell 42'
key C-b 1
key d 4
show "back at the list"
has "the list shows crashed (exit 0)" 'desk-shell-g1-0 +crashed \(exit 0\)'
key q 3

say "the first real agent file, on a stand-in"
send "clear; $(line one-screen 'marvel work my-agent.toml')" 7
send clear 1
send "$(line one-screen 'marvel get sessions -w --columns')" 5
show "columns view"
has "the columns" 'AGENT NAME +STATE +HEALTH +CTX% +LLM +ACCOUNT +TOUT +COST'
has "the helper is listed" 'first-helper-g1-0 +running'
key q 3

say "remove the demo"
send "clear; $(line one-screen 'marvel delete workspace demo-desk')" 7
send 'clear; marvel get sessions --columns name,state,health' 3
show "after delete"
hasnt "the demo agents are gone" 'desk-(writer|tester|shell)'
has "the other group stays" 'first-helper-g1-0 +running'

say "close the window; a new one lists the agents"
reader kill-server
sleep 5
open_window
send 'marvel get sessions --columns name,state,health' 3
show "new window"
has "Marvel survived the window" 'first-helper-g1-0 +running'
send 'clear; marvel stop --teardown' 5
reader kill-server
sleep 2

say "door two: my-accounts.toml on stand-ins"
open_window
send "$(line one-screen 'marvel daemon')" 4
send "clear; $(line keep-working 'marvel work my-accounts.toml')" 8
send clear 1
send "$(line keep-working 'marvel get sessions -w --columns')" 5
show "backend view"
has "the columns" 'AGENT NAME +STATE +HEALTH +BACKEND'
has "bedrock agent reads bedrock" 'desk-bedrock-g1-0 +running +[a-z]+ +bedrock'
has "codex agent listed" 'desk-codex-g1-0 +running'
key q 3
send 'echo "closed rc=$?"' 2
show "after q"
has "q closes the list" '^closed rc=0'
send 'clear; marvel stop --teardown' 5
reader kill-server
sleep 2

up() { (cd "$w" && e marvel daemon >>marvel.log 2>&1 &); sleep 5; }
down() { m stop --teardown; sleep 4; }

say "the mismatch, marked and named by marvel backend verify"
printf '%s\n' '[workspace]' 'name = "demo-desk"' '' '[[team]]' 'name = "desk"' '' '  [[team.role]]' '  name = "helper"' \
  '  replicas = 1' '  [team.role.runtime]' '  image = "claude"' '  command = "claude"' \
  '  backend = "default"' '  env = { CLAUDE_CODE_USE_BEDROCK = "1" }' >"$w/mismatch.toml"
up
m work mismatch.toml
sleep 6
seen=$(m get sessions --columns name,state,health,backend 2>&1)
printf '%s\n' "$seen"
has "marked in the list" 'bedrock!default'
seen=$(m backend verify 2>&1)
printf '%s\n' "$seen"
has "named by backend verify" 'declared default but the spawn environment resolves to bedrock'
down

say "a quiet agent is marked; a plain program is not"
printf '%s\n' 'function on_tick(pct, tick)' '  if tick >= 10 then' '    local t = os.time()' \
  '    while os.time() - t < 150 do end' '  end' 'end' >"$w/freeze.lua"
sim() { printf '\n  [[team.role]]\n  name = "%s"\n  replicas = 1\n  activity_timeout = "10s"\n  [team.role.runtime]\n  image = "simulator"\n  command = "marvel-simulator"\n  args = ["--tick", "1000"%s]\n' "$1" "$2"; }
{
  printf '[workspace]\nname = "demo-desk"\n\n[[team]]\nname = "desk"\n'
  sim writer ""
  sim tester ", \"--script\", \"$w/freeze.lua\""
  printf '\n  [[team.role]]\n  name = "plain"\n  replicas = 1\n  activity_timeout = "10s"\n  [team.role.runtime]\n  command = "sh"\n  args = ["-c", "sleep 600"]\n'
} >"$w/stall.toml"
up
m work stall.toml
sleep 36
seen=$(m get sessions --columns name,state,health 2>&1)
printf '%s\n' "$seen"
has "the quiet agent is marked" 'desk-tester-g1-0 .*\(stalled\)'
hasnt "the reporting agent is not marked" 'desk-writer-g1-0 .*stalled'
hasnt "the plain program is not marked" 'desk-plain-g1-0 .*stalled'
down

say "result: fails=$fails"
[[ $fails -eq 0 ]]
