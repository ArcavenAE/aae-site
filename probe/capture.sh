#!/usr/bin/env bash
# Capture the one-screen page's real output and check its commands, on a CI
# runner only. Scratch HOME, TMPDIR and TMUX_TMPDIR; no sign-in, no model call.
# Every saved file is the command's own output, never edited.
set -uo pipefail

[[ "${GITHUB_ACTIONS:-}" == "true" ]] || { echo "runs in CI only" >&2; exit 1; }

release=alpha-20270101-024151-b4e8da9
base="https://github.com/ArcavenAE/marvel/releases/download/$release"
root=$(mktemp -d /tmp/fp.XXXXXX)
bin="$root/bin"
out="${GITHUB_WORKSPACE}/capture"
mkdir -p "$bin" "$root/h" "$root/t" "$root/x" "$root/w" "$out"
fetch() {
  curl -fsSL --retry 3 -o "$bin/$2" "$base/$1" || exit 1
  echo "$3  $bin/$2" | sha256sum -c - || exit 1
  chmod 755 "$bin/$2"
}
fetch marvel-linux-amd64 marvel ab20d6da69f60266979300c39d84acd36f1aeb343f1d9fc2ec04047046007e8a
fetch marvel-simulator-linux-amd64 marvel-simulator 5b1653eeb2eb7a7ea7872bd149d339b43b36f454ed80adee2c6068b049663e38

sys_path="$bin:/usr/local/bin:/usr/bin:/bin"
m() { env -i HOME="$root/h" PATH="$sys_path" TMPDIR="$root/t" TMUX_TMPDIR="$root/x" TERM=xterm-256color LANG=C.UTF-8 "$@"; }
say() { printf '\n===== %s\n' "$*"; }
host=$(hostname)
w="$root/w"

shell_role() {
  printf '\n  [[team.role]]\n  name = "%s"\n  replicas = 1\n  [team.role.runtime]\n  command = "sh"\n' "$1"
  [[ $1 == shell ]] || printf "  args = ['-c', 'while true; do echo \"%s working \$(date +%%T)\"; sleep 2; done']\n" "$1"
}
{
  printf '# This file starts three agents. Each one is a plain shell program.\n[workspace]\nname = "demo-desk"\n\n[[team]]\nname = "desk"\n'
  shell_role writer
  shell_role tester
  shell_role shell
} >"$w/marvel-demo.toml"

sim_role() {
  printf '\n  [[team.role]]\n  name = "%s"\n  replicas = 1\n  activity_timeout = "10s"\n  [team.role.runtime]\n  image = "simulator"\n  command = "marvel-simulator"\n  args = ["--tick", "1000"%s]\n' "$1" "$2"
}
{
  printf '[workspace]\nname = "demo-desk"\n\n[[team]]\nname = "desk"\n'
  sim_role writer ""
  sim_role tester ", \"--script\", \"$w/freeze.lua\""
  sim_role reviewer ""
} >"$w/stall.toml"

printf '%s\n' 'function on_tick(pct, tick)' '  if tick >= 10 then' '    local t = os.time()' \
  '    while os.time() - t < 150 do end' '  end' 'end' >"$w/freeze.lua"

printf '%s\n' '# Your first real agent. Marvel marks it (stalled) after 10 minutes with no activity.' \
  '[workspace]' 'name = "my-agents"' '' '[[team]]' 'name = "first"' '' '  [[team.role]]' '  name = "helper"' \
  '  replicas = 1' '  activity_timeout = "10m"' '  [team.role.runtime]' '  image = "claude"' '  command = "claude"' \
  '  context_feed = "statusline"' '  prompt = "Say hello, then wait for me."' >"$w/my-agent.toml"

printf '#!/bin/sh\necho "stand-in for claude"\nexec sleep 600\n' >"$bin/claude"
chmod 755 "$bin/claude"

up() { (cd "$w" && m marvel daemon >marvel.log 2>&1 &) ; sleep 5; }
down() { m marvel stop --teardown; sleep 4; }
cols=name,state,health

say "door one: the demo file"
up
(cd "$w" && m marvel work marvel-demo.toml)
sleep 7
m marvel get sessions --columns $cols | tee "$out/list.txt"
for a in shell tester writer; do
  say "screen of desk-$a"
  m marvel capture "demo-desk/desk-$a-g1-0" | tee "$out/screen-$a.txt" | tail -6
done

say "ending one program: exit in the shell agent"
m marvel inject demo-desk/desk-shell-g1-0 exit --key Enter
sleep 3
m marvel get sessions --columns $cols
sleep 45
say "45 seconds later"
m marvel get sessions --columns $cols,age

say "the first real agent file, with a stand-in for claude"
(cd "$w" && m marvel work my-agent.toml)
sleep 6
m marvel get sessions --columns name,state,health,context,llm,account,tout,cost

say "removing the demo leaves the other group"
m marvel delete workspace demo-desk
sleep 6
m marvel get sessions --columns $cols
down

say "the quiet agent"
up
(cd "$w" && m marvel work stall.toml)
sleep 6
m marvel get sessions --columns $cols | tee "$out/quiet-before.txt"
sleep 30
m marvel get sessions --columns $cols | tee "$out/quiet-after.txt"
down
m marvel version | head -1 >"$out/version.txt"

say "computer name in a saved file?"
grep -l -- "$host" "$out"/* || echo "none"

say "the Homebrew lines"
export PATH="/home/linuxbrew/.linuxbrew/bin:$PATH"
export HOMEBREW_NO_AUTO_UPDATE=1
brew tap arcavenae/tap && brew trust --tap arcavenae/tap && brew install arcavenae/tap/marvel && "$(brew --prefix)/bin/marvel" version
echo "brew rc=$?"
exit 0
