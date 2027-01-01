#!/usr/bin/env bash
# Run the commands the two door pages show, taken from the pages themselves at a
# pinned commit. CI only. Scratch HOME and tmux directory for marvel, stand-ins
# for claude and codex, no sign-in and no model call. The Homebrew lines run
# under the runner's own HOME.
set -uo pipefail

[[ "${GITHUB_ACTIONS:-}" == "true" ]] || { echo "runs in CI only" >&2; exit 1; }

pages=4fff02f5ad110af8e4a0fa60d660a0d79513757f
release=alpha-20270101-024151-b4e8da9
root=$(mktemp -d /tmp/pp.XXXXXX)
bin="$root/bin"
w="$root/w"
mkdir -p "$bin" "$root/h" "$root/t" "$root/x" "$w"
fail=0
say() { printf '\n===== %s\n' "$*"; }
host=$(hostname)
redact() { sed "s/$host/<this computer>/g"; }

git fetch -q --depth 1 origin "$pages" || exit 1
page() { git show "$pages:src/content/docs/$1.mdx"; }
# The fenced block of page $1 that holds the text $2, without its fences.
block() {
  page "$1" | awk -v want="$2" '
    /^```/ { if (p) { if (index(b, want)) { printf "%s", b; exit } p = 0 } else { p = 1; b = "" } next }
    p { b = b $0 "\n" }'
}
line() { block "$1" "$2" | grep -F -- "$2" | head -1; }

say "the Homebrew lines, as the page has them"
export PATH="/home/linuxbrew/.linuxbrew/bin:$PATH"
export HOMEBREW_NO_AUTO_UPDATE=1
if brew list --versions tmux; then echo "tmux is already installed by Homebrew"; exit 1; fi
echo "no tmux from Homebrew before"
block one-screen 'brew install tmux' >"$root/brew.sh"
cat "$root/brew.sh"
bash -eo pipefail "$root/brew.sh"
rc=$?
echo "brew lines rc=$rc"
[[ $rc -eq 0 ]] || exit 1
brew list --versions tmux marvel
prefix=$(brew --prefix)
"$prefix/bin/tmux" -V
"$prefix/bin/marvel" version | head -1

# The watch views use the release the page's output was taken from.
base="https://github.com/ArcavenAE/marvel/releases/download/$release"
curl -fsSL --retry 3 -o "$bin/marvel" "$base/marvel-linux-amd64" || exit 1
echo "ab20d6da69f60266979300c39d84acd36f1aeb343f1d9fc2ec04047046007e8a  $bin/marvel" | sha256sum -c - || exit 1
printf '#!/bin/sh\necho "stand-in for claude"\nexec sleep 600\n' >"$bin/claude"
printf '#!/bin/sh\necho "stand-in for codex"\nexec sleep 600\n' >"$bin/codex"
chmod 755 "$bin/marvel" "$bin/claude" "$bin/codex"

block one-screen 'name = "my-agents"' >"$w/my-agent.toml"
block keep-working 'name = "my-accounts"' >"$w/my-accounts.toml"
daemon=$(line one-screen 'marvel daemon')

e() { env -i HOME="$root/h" PATH="$bin:$prefix/bin:/usr/bin:/bin" TMPDIR="$root/t" TMUX_TMPDIR="$root/x" TERM=xterm-256color LANG=C.UTF-8 "$@"; }
reader() { e "$prefix/bin/tmux" -L reader "$@"; }
send() { reader send-keys -t w -l -- "$1"; reader send-keys -t w Enter; sleep "$2"; }
shot() { reader capture-pane -p -t w | redact; }

# $1 page, $2 file named on the page, then the column titles the view must show.
watch() {
  local pg=$1 file=$2 cmd seen title
  shift 2
  cmd=$(line "$pg" 'marvel get sessions -w --columns')
  say "$pg: $cmd"
  reader -f /dev/null new-session -d -s w -x 120 -y 30 -c "$w" bash --norc --noprofile
  send "$daemon" 3
  send "$(line "$pg" "marvel work $file")" 8
  send clear 1
  send "$cmd" 6
  seen=$(shot)
  printf '%s\n' "--- the view" "$seen"
  for title in "$@"; do
    grep -F 'AGENT NAME' <<<"$seen" | grep -qw -- "$title" || { echo "MISSING column $title"; fail=1; }
  done
  grep -q 'q:quit' <<<"$seen" || { echo "the view did not open"; fail=1; }
  reader send-keys -t w q
  sleep 2
  send 'echo "back rc=$?"' 1
  seen=$(shot)
  printf '%s\n' "--- after q" "$seen"
  grep -q '^back rc=0' <<<"$seen" || { echo "q did not return to the shell"; fail=1; }
  send 'marvel stop --teardown' 4
  reader kill-server
  sleep 1
}

watch one-screen my-agent.toml STATE HEALTH 'CTX%' LLM ACCOUNT TOUT COST
watch keep-working my-accounts.toml STATE HEALTH BACKEND

say "result: fail=$fail"
exit "$fail"
