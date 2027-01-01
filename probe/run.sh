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

say "door one file and list, as soon as the daemon is up"
(cd "$root/w" && m marvel work marvel-demo.toml)
sleep 6
m marvel get sessions 2>&1 | redact

say "the list in a 100 column window (get sessions -w)"
m tmux -L probe new-session -d -x 100 -y 30 "marvel get sessions -w"
sleep 5
m tmux -L probe capture-pane -p | redact
say "does the captured window name the computer?"
m tmux -L probe capture-pane -p | grep -c -- "$host" || true
m tmux -L probe kill-server

say "anything that runs in a terminal"
(cd "$root/w" && m marvel work any.toml)
sleep 6
m marvel get sessions 2>&1 | redact
for role in py unreleased; do
  key=$(m marvel get sessions 2>/dev/null | grep -o "any-tool/[a-z0-9-]*$role[a-z0-9-]*" | head -1)
  say "capture $key"
  [[ -n "$key" ]] && m marvel capture "$key" 2>&1 | grep -v '^$' | head -5
done

say "frozen marks: before"
(cd "$root/w" && m marvel work stall.toml)
sleep 30
m marvel get sessions 2>&1 | redact
say "stop one simulator and wait 60s"
frozen=$(pgrep -f 'marvel-simulator .*to-freeze' | head -1)
echo "stopping pid ${frozen:-none}"
[[ -n "$frozen" ]] && kill -STOP "$frozen"
sleep 60
m marvel get sessions 2>&1 | redact
say "events"
m marvel events 2>&1 | redact | tail -20
[[ -n "$frozen" ]] && kill -CONT "$frozen" 2>/dev/null

say "connects to a network address"
grep -E 'sa_family=AF_INET6?' "$root/connects.txt" | sed -E 's/^[0-9]+ +//' | sort | uniq -c | head -40
echo "lines traced: $(wc -l <"$root/connects.txt")"
echo "unix socket connects: $(grep -c AF_UNIX "$root/connects.txt")"

say "marvel.log, last lines"
tail -15 "$root/w/marvel.log" | redact

say "teardown"
m marvel stop --teardown 2>&1
exit 0
