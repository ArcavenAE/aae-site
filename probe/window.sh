#!/usr/bin/env bash
# Does the daemon started on the one-screen page outlive the terminal window it
# was started in, under zsh? CI only. Scratch HOME and tmux directory, no
# sign-in and no model call. The control starts it without nohup.
set -uo pipefail

[[ "${GITHUB_ACTIONS:-}" == "true" ]] || { echo "runs in CI only" >&2; exit 1; }

release=alpha-20270101-024151-b4e8da9
root=$(mktemp -d /tmp/wp.XXXXXX)
bin="$root/bin"
mkdir -p "$bin"
curl -fsSL --retry 3 -o "$bin/marvel" "https://github.com/ArcavenAE/marvel/releases/download/$release/marvel-linux-amd64" || exit 1
echo "ab20d6da69f60266979300c39d84acd36f1aeb343f1d9fc2ec04047046007e8a  $bin/marvel" | sha256sum -c - || exit 1
chmod 755 "$bin/marvel"

fail=0
try() {
  name=$1 start=$2 want=$3
  d="$root/$name"
  mkdir -p "$d/h" "$d/t" "$d/x" "$d/w"
  printf '[workspace]\nname = "demo-desk"\n\n[[team]]\nname = "desk"\n\n  [[team.role]]\n  name = "shell"\n  replicas = 1\n  [team.role.runtime]\n  command = "sh"\n' >"$d/w/marvel-demo.toml"
  e() { env -i HOME="$d/h" PATH="$bin:/usr/local/bin:/usr/bin:/bin" TMPDIR="$d/t" TMUX_TMPDIR="$d/x" TERM=xterm-256color LANG=C.UTF-8 "$@"; }
  # The reader's terminal window: a tmux server of its own running zsh.
  e tmux -L reader -f /dev/null new-session -d -s w -x 120 -y 30 -c "$d/w" zsh -f
  send() { e tmux -L reader send-keys -t w "$1" Enter; sleep "$2"; }
  send 'unset TMUX TMUX_PANE; setopt | grep -ci nohup >hup.txt' 1
  send "$start" 1
  send 'echo $! >daemon.pid' 1
  send 'marvel work marvel-demo.toml' 5
  if [[ $name == nohup ]]; then send "$start" 2; fi
  pid=$(cat "$d/w/daemon.pid")
  echo "== $name: daemon pid $pid before the window closes: $(ps -o stat= -p "$pid" || echo gone)"
  e tmux -L reader kill-server
  sleep 5
  if kill -0 "$pid" 2>/dev/null; then got=alive; else got=gone; fi
  echo "== $name: daemon after the window closes: $got (want $want)"
  [[ $got == "$want" ]] || fail=1
  echo "== $name: a new shell lists:"
  (cd "$d/w" && e zsh -fc 'marvel get sessions 2>&1' | sed "s/$(hostname)/<this computer>/g")
  echo "== $name: marvel.log, last lines"
  tail -4 "$d/w/marvel.log" | sed "s/$(hostname)/<this computer>/g"
  (cd "$d/w" && e marvel stop --teardown >/dev/null 2>&1)
}

try plain 'marvel daemon >>marvel.log 2>&1 &' gone
try nohup 'nohup marvel daemon >>marvel.log 2>&1 &' alive
exit "$fail"
