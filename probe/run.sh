#!/usr/bin/env bash
# Check the front page's claims on a released marvel, on a CI runner only.
# Scratch HOME, TMPDIR and TMUX_TMPDIR; no sign-in and no model call.
set -uo pipefail

[[ "${GITHUB_ACTIONS:-}" == "true" ]] || { echo "runs in CI only" >&2; exit 1; }

release=alpha-20270101-024151-b4e8da9
base="https://github.com/ArcavenAE/marvel/releases/download/$release"
root=$(mktemp -d /tmp/fp.XXXXXX)
bin="$root/bin"
mkdir -p "$bin" "$root/h" "$root/t" "$root/x" "$root/w"
fetch() {
  curl -fsSL --retry 3 -o "$bin/$2" "$base/$1" || exit 1
  echo "$3  $bin/$2" | sha256sum -c - || exit 1
  chmod 755 "$bin/$2"
}
fetch marvel-linux-amd64 marvel ab20d6da69f60266979300c39d84acd36f1aeb343f1d9fc2ec04047046007e8a
fetch marvel-simulator-linux-amd64 marvel-simulator 5b1653eeb2eb7a7ea7872bd149d339b43b36f454ed80adee2c6068b049663e38
cp /bin/bash "$bin/next-month-tool"

sys_path="$bin:/usr/local/bin:/usr/bin:/bin"
m() { env -i HOME="$root/h" PATH="$sys_path" TMPDIR="$root/t" TMUX_TMPDIR="$root/x" TERM=xterm-256color LANG=C.UTF-8 "$@"; }
say() { printf '\n===== %s\n' "$*"; }
host=$(hostname)
redact() { sed "s/$host/<this computer>/g"; }

cat >"$root/w/marvel-demo.toml" <<'TOML'
# This file starts three agents. Each one is a plain shell program.
[workspace]
name = "demo-desk"

[[team]]
name = "desk"

  [[team.role]]
  name = "writer"
  replicas = 1
  [team.role.runtime]
  command = "sh"
  args = ['-c', 'while true; do echo "writer working $(date +%T)"; sleep 2; done']

  [[team.role]]
  name = "tester"
  replicas = 1
  [team.role.runtime]
  command = "sh"
  args = ['-c', 'while true; do echo "tester working $(date +%T)"; sleep 2; done']

  [[team.role]]
  name = "shell"
  replicas = 1
  [team.role.runtime]
  command = "sh"
TOML

# Anything that runs in a terminal: a python program, a full-screen system tool,
# and a binary under a name marvel has never seen.
cat >"$root/w/any.toml" <<TOML
[workspace]
name = "any-tool"

[[team]]
name = "mixed"

  [[team.role]]
  name = "py"
  replicas = 1
  [team.role.runtime]
  command = "python3"
  args = ['-c', 'import time; print("python is here", flush=True); time.sleep(600)']

  [[team.role]]
  name = "top"
  replicas = 1
  [team.role.runtime]
  command = "top"

  [[team.role]]
  name = "unreleased"
  replicas = 1
  [team.role.runtime]
  command = "next-month-tool"
  args = ['-c', 'echo "a tool marvel has never heard of"; sleep 600']
TOML

# A frozen agent that reports activity, beside one that keeps reporting.
cat >"$root/w/stall.toml" <<'TOML'
[workspace]
name = "stall"

[[team]]
name = "crew"

  [[team.role]]
  name = "frozen"
  replicas = 1
  activity_timeout = "20s"
  [team.role.runtime]
  image = "simulator"
  command = "marvel-simulator"
  args = ["--tick", "1000", "--name", "to-freeze"]

  [[team.role]]
  name = "moving"
  replicas = 1
  activity_timeout = "20s"
  [team.role.runtime]
  image = "simulator"
  command = "marvel-simulator"
  args = ["--tick", "1000", "--name", "keeps-going"]

  [[team.role]]
  name = "plain"
  replicas = 1
  activity_timeout = "20s"
  [team.role.runtime]
  command = "sh"
  args = ['-c', 'sleep 600']
TOML

say "version"
m marvel version

say "daemon, with every outbound connection traced"
command -v strace || echo "NO STRACE"
m strace -f -qq -e trace=connect -o "$root/connects.txt" marvel daemon >"$root/w/marvel.log" 2>&1 &
sleep 5

# tmux resumes a stopped pane process, so the freeze comes from inside: after ten
# ticks the hook blocks the simulator's loop, for at most 150 seconds.
cat >"$root/w/freeze.lua" <<'LUA'
function on_tick(pct, tick)
  if tick >= 10 then
    local t = os.time()
    while os.time() - t < 150 do end
  end
end
LUA
sed -i "s|\"--name\", \"to-freeze\"|\"--name\", \"to-freeze\", \"--script\", \"$root/w/freeze.lua\"|" "$root/w/stall.toml"
(cd "$root/w" && m marvel work stall.toml)
for wait in 8 42 30; do
  sleep "$wait"
  say "after another ${wait}s"
  m marvel get sessions 2>&1 | redact
done
say "events"
m marvel events 2>&1 | redact | grep stall | grep -vE 'session\.(created|first-prompt)' | tail -10

say "connects to a network address"
grep -E 'sa_family=AF_INET6?' "$root/connects.txt" | sed -E 's/^[0-9]+ +//' | sort | uniq -c | head -40
echo "lines traced: $(wc -l <"$root/connects.txt")"
echo "unix socket connects: $(grep -c AF_UNIX "$root/connects.txt")"

say "marvel.log, last lines"
tail -15 "$root/w/marvel.log" | redact

say "teardown"
m marvel stop --teardown 2>&1
exit 0
