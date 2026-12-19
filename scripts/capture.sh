#!/usr/bin/env bash
# Capture one command run on scratch state and write the transcript a public
# docs page can cite.
#
#   scripts/capture.sh <name>
#
# It writes transcripts/<name>.txt: three header lines (the command, the date
# and the source commit), a blank line, then each beat as a "$ command" line
# followed by what it printed. tests/test_transcripts.py holds every committed
# transcript to those rules.
#
# A capture must not reach a live bus or daemon, so the script stops before it
# starts a daemon, a bus or a capture tool (only the shell, env, grep, cut and tr
# have run) when a MARVEL_, DIRECTOR_ or NATS_ variable is set, or when the
# name is not a plain lowercase word. It looks the tools up on PATH only (no
# absolute path), runs the shim under a scratch HOME and TMPDIR, and starts its
# own bus on localhost with director-tape-bus. The workflow .github/workflows/
# capture.yml puts pinned, checksum-verified tools on PATH; nothing here
# downloads. The shim launcher is adapted from marvel's scripts/c1-mcp.sh.
#
# CAPTURE_SOURCE_COMMIT names the commit of the code the tools were built from,
# 40 lowercase hex, and goes into the header. Linux amd64 is where it runs.
set -euo pipefail

die() {
  echo "capture: $*" >&2
  exit 1
}

# Written without a pipe into a quiet grep, which can lose a race to the writer.
# Only the names are printed, never a value.
fleet_vars=$(env | grep -E '^(MARVEL|DIRECTOR|NATS)_' | cut -d= -f1 || true)
[[ -z "$fleet_vars" ]] || die "refusing to run with $(echo "$fleet_vars" | tr '\n' ' ')set: unset every MARVEL_, DIRECTOR_ and NATS_ variable, so a capture cannot reach a live bus or daemon"

name=${1:-}
[[ -n "$name" ]] || die "usage: capture.sh <name>"
[[ "$name" =~ ^[a-z0-9][a-z0-9-]*$ ]] || die "the name must be lowercase letters, digits and hyphens, and start with a letter or digit"

# The tools the bus needs, looked up on PATH. Running --version is the first
# bus or capture tool the script starts, after the checks above.
for tool in nats-server nats; do
  command -v "$tool" >/dev/null || die "$tool is not on PATH"
  "$tool" --version >&2 || die "$tool --version failed"
done
for tool in director-mcp director-tape-bus; do
  command -v "$tool" >/dev/null || die "$tool is not on PATH"
done

commit=${CAPTURE_SOURCE_COMMIT:-}
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || die "CAPTURE_SOURCE_COMMIT must be a 40-character lowercase hex commit"

case "$name" in
  two-seats) ;;
  *) die "unknown capture: $name" ;;
esac

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
scratch=$(mktemp -d "${TMPDIR:-/tmp}/capture.XXXXXX")
mkdir -p "$scratch/h" "$scratch/tmp" "$scratch/tmux"
bus_dir="$scratch/bus"
bus_started=""

cleanup() {
  local rc=$?
  trap - EXIT
  if [[ -n "$bus_started" ]]; then
    director-tape-bus stop "$bus_dir" >&2 || rc=1
  fi
  if ((rc != 0)); then
    echo "capture: failed" >&2
    for f in "$scratch/transcript.txt" "$scratch/shim.err"; do
      if [[ -f "$f" ]]; then
        echo "---- ${f##*/}" >&2
        sed "s|$scratch|<scratch>|g" "$f" >&2
      fi
    done
  fi
  exit "$rc"
}
trap cleanup EXIT

bus_out=$(env -i HOME="$scratch/h" TMPDIR="$scratch/tmp" TMUX_TMPDIR="$scratch/tmux" PATH="$PATH" \
  director-tape-bus start --dir "$bus_dir") || die "the scratch bus did not start"
bus_started=1
nats_url=$(printf '%s\n' "$bus_out" | sed -n 's/^NATS_URL=//p')
[[ "$nats_url" == nats://127.0.0.1:* ]] || die "the scratch bus is not on localhost: $nats_url"

# mcp ID TOOL ARGS-JSON launches the shim once for one identity, sends one tool
# call, and prints the reply text and "shim exit: N". The shim cancels a call
# still running when its stdin closes and answers "bus connecting" until its bus
# is up, so stdin stays open until a real reply is written (20 seconds at most)
# and a "bus connecting" reply is sent again. The shim is ended at 30 seconds.
mcp() {
  local id=$1 tool=$2 args=$3
  local out="$scratch/mcp.out" err="$scratch/mcp.err" n=2 end pid status=0 line text reply
  : >"$out"
  : >"$err"
  local init='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"capture","version":"0"}}}'
  local callfmt='{"jsonrpc":"2.0","id":%s,"method":"tools/call","params":{"name":"%s","arguments":%s}}\n'
  {
    printf '%s\n' "$init"
    printf '%s\n' '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    printf "$callfmt" "$n" "$tool" "$args"
    end=$((SECONDS + 20))
    while ((SECONDS < end)); do
      sleep 0.1
      reply=$(grep -F "\"id\":$n," "$out" || true)
      [[ -n "$reply" ]] || continue
      if [[ "$reply" == *"bus connecting"* ]]; then
        sleep 0.3
        n=$((n + 1))
        printf "$callfmt" "$n" "$tool" "$args"
        continue
      fi
      break
    done
    sleep 0.5
  } | env -i HOME="$scratch/h" TMPDIR="$scratch/tmp" PATH="$PATH" NATS_URL="$nats_url" \
    DIRECTOR_TEAM=demo DIRECTOR_WORKSPACE=demo DIRECTOR_AGENT_ID="$id" \
    director-mcp >"$out" 2>"$err" &
  pid=$!
  end=$((SECONDS + 30))
  while kill -0 "$pid" 2>/dev/null; do
    if ((SECONDS >= end)); then
      kill -TERM "$pid" 2>/dev/null || true
      break
    fi
    sleep 0.2
  done
  wait "$pid" || status=$?
  {
    echo "== $id $tool (exit $status)"
    cat "$err"
  } >>"$scratch/shim.err"
  line=$(grep -E '"id":([2-9]|[1-9][0-9]+),' "$out" | tail -n 1 || true)
  [[ -n "$line" ]] || die "$id $tool: the shim wrote no reply (exit $status)"
  text=$(printf '%s\n' "$line" | sed -n 's/.*"text":"//;s/","type":"text"}\].*$//;s/\\n/\n/g;s/\\"/"/g;p')
  [[ "$line" != *'"isError":true'* ]] || die "$id $tool: the shim returned an error: $text"
  printf '%s\n' "$text"
  echo "shim exit: $status"
}

# beat prints the command line as a reader types it, then runs it.
beat() {
  printf "\$ mcp %s %s '%s'\n" "$1" "$2" "$3"
  mcp "$@"
  echo
}

body="$scratch/transcript.txt"
{
  echo "# check the scratch bus"
  echo '$ director-mcp --preflight'
  preflight_status=0
  env -i HOME="$scratch/h" TMPDIR="$scratch/tmp" PATH="$PATH" NATS_URL="$nats_url" \
    DIRECTOR_TEAM=demo DIRECTOR_WORKSPACE=demo DIRECTOR_AGENT_ID=alice \
    director-mcp --preflight 2>&1 || preflight_status=$?
  echo "exit: $preflight_status"
  echo
  echo "# alice sends bob a question"
  beat alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Deploy to staging now, or wait for the freeze to lift?"}'
  echo "# bob waits and reads it"
  beat bob wait_for_message '{"max":1}'
} >"$body"

# Nothing from the recording host may stay in the transcript.
sed -i "s|$scratch|<scratch>|g" "$body"

mkdir -p "$repo/transcripts"
{
  echo "# command: director-mcp --preflight, then send_message as alice and wait_for_message as bob, on a scratch bus"
  echo "# date: $(date -u +%F)"
  echo "# commit: $commit"
  echo
  cat "$body"
} >"$repo/transcripts/$name.txt"
echo "capture: wrote transcripts/$name.txt" >&2
