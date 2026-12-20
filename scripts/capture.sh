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
#
# Three captures (manifest-refused, supervises, review-team) run a scratch marvel
# daemon and not a scratch bus. They read the pinned marvel binary, the simulator
# and the example manifests from the directory CAPTURE_MARVEL_DIR names, which the
# workflow fills and checks by sha256; nothing here downloads. The daemon runs under
# a scratch HOME and TMUX_TMPDIR with no login and no model call, and the roles run the
# marvel simulator. supervises runs on a copy of its manifest whose runtime image and
# command name the simulator, made by the swap script the supervises case calls.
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

# The names a capture can have. Each is also a choice of the workflow input in
# .github/workflows/capture.yml, and tests/test_captures.py holds the two lists equal.
kind=director
case "$name" in
  two-seats) ;;
  blocked-on-me) ;;
  ask-outlived) ;;
  ask-ledger) ;;
  mixed-fleet) ;;
  relay-refused) ;;
  manifest-refused) kind=marvel ;;
  supervises) kind=marvel ;;
  review-team) kind=marvel ;;
  *) die "unknown capture: $name" ;;
esac

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
scratch=$(mktemp -d "${TMPDIR:-/tmp}/capture.XXXXXX")
mkdir -p "$scratch/h" "$scratch/tmp" "$scratch/tmux"
bus_dir="$scratch/bus"
bus_started=""
hold_pids=()

cleanup() {
  local rc=$?
  trap - EXIT
  # A seat held open for a capture is ended by its own pid.
  for pid in ${hold_pids[@]+"${hold_pids[@]}"}; do
    kill -TERM "$pid" 2>/dev/null || true
  done
  if declare -F marvel_cleanup >/dev/null; then
    marvel_cleanup || rc=1
  fi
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

nats_url=""
if [[ "$kind" == director ]]; then
  bus_out=$(env -i HOME="$scratch/h" TMPDIR="$scratch/tmp" TMUX_TMPDIR="$scratch/tmux" PATH="$PATH" \
    director-tape-bus start --dir "$bus_dir") || die "the scratch bus did not start"
  bus_started=1
  nats_url=$(printf '%s\n' "$bus_out" | sed -n 's/^NATS_URL=//p')
  [[ "$nats_url" == nats://127.0.0.1:* ]] || die "the scratch bus is not on localhost: $nats_url"
fi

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
    ${shim_cluster:+DIRECTOR_CLUSTER=$shim_cluster} \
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
  if [[ "$line" == *'"isError":true'* ]]; then
    # A capture that shows a refusal sets allow_error for that one call.
    [[ -n "${allow_error:-}" ]] || die "$id $tool: the shim returned an error: $text"
    printf '%s\n' "$text"
    echo "tool result: error"
    echo "shim exit: $status"
    return 0
  fi
  printf '%s\n' "$text"
  echo "shim exit: $status"
}

# beat prints the command line as a reader types it, then runs it. The reply is
# kept in last.out, so a later beat can read an id out of it.
beat() {
  printf "\$ mcp %s %s '%s'\n" "$1" "$2" "$3"
  mcp "$@" >"$scratch/last.out"
  cat "$scratch/last.out"
  echo
}

# last_field NAME prints the value of "NAME": "value" from the last reply, or stops.
last_field() {
  local v
  v=$(sed -n "s/.*\"$1\": \"\([^\"]*\)\".*/\1/p" "$scratch/last.out" | head -n 1)
  [[ -n "$v" ]] || die "the last reply has no $1"
  printf '%s\n' "$v"
}

# cli runs a director-mcp command line that needs no identity, only the bus, and
# prints it as a reader types it, with its output and exit status.
cli() {
  local out rc=0
  printf '$ director-mcp %s\n' "$*"
  out=$(env -i HOME="$scratch/h" TMPDIR="$scratch/tmp" PATH="$PATH" NATS_URL="$nats_url" \
    director-mcp "$@" 2>&1) || rc=$?
  printf '%s\n' "$out"
  echo "exit: $rc"
  echo
}

# hold_shim ID FD starts a shim for ID that stays up, so its presence row stays
# live while later calls run. Its stdin is a fifo held open on descriptor FD, and
# it is ended by its pid when the script ends.
hold_shim() {
  local id=$1 fd=$2 fifo="$scratch/hold-$1.fifo"
  local init='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"capture","version":"0"}}}'
  mkfifo "$fifo"
  env -i HOME="$scratch/h" TMPDIR="$scratch/tmp" PATH="$PATH" NATS_URL="$nats_url" \
    DIRECTOR_TEAM=demo DIRECTOR_WORKSPACE=demo DIRECTOR_AGENT_ID="$id" \
    director-mcp <"$fifo" >"$scratch/hold-$id.out" 2>>"$scratch/shim.err" &
  hold_pids+=("$!")
  eval "exec $fd>\"\$fifo\""
  printf '%s\n' "$init" >&"$fd"
  printf '%s\n' '{"jsonrpc":"2.0","method":"notifications/initialized"}' >&"$fd"
}

# wait_live ID stops until the roster shows ID, for 30 seconds at most.
wait_live() {
  local i out
  for i in $(seq 30); do
    out=$(mcp alice list_roster '{}' 2>/dev/null || true)
    [[ "$out" == *"$1"* ]] && return 0
    sleep 1
  done
  die "$1 never appeared on the roster"
}


# ---- the scratch marvel daemon (manifest-refused, supervises, review-team) ----

daemon_pid=""
tmux_server=""
mw="$scratch/w"
sock="$scratch/h/.marvel/run/marvel.sock"
clean_env=()

# bounded runs a command with a limit in seconds and stops it by pid at the
# limit, so no step of a capture can hang.
bounded() {
  local limit=$1 pid end
  shift
  "$@" &
  pid=$!
  end=$((SECONDS + limit))
  while kill -0 "$pid" 2>/dev/null; do
    if ((SECONDS >= end)); then
      kill -TERM "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
      echo "capture: no finish within ${limit}s: $*" >&2
      return 124
    fi
    sleep 0.2
  done
  wait "$pid"
}

# m replaces the shell that calls it, so that a stop by pid reaches marvel itself.
# Call it only through bounded, which gives it a shell of its own.
m() {
  cd "$mw" && exec "${clean_env[@]}" "$scratch/pbin/marvel" --socket "$sock" "$@"
}

daemon_alive() {
  [[ -n "$daemon_pid" ]] && kill -0 "$daemon_pid" 2>/dev/null
}

marvel_cleanup() {
  local end rc=0
  if daemon_alive; then
    echo "capture: marvel events:" >&2
    bounded 15 m events -n 100 >&2 2>&1 || true
    bounded 30 m stop --teardown >&2 || true
    end=$((SECONDS + 15))
    while daemon_alive && ((SECONDS < end)); do sleep 0.2; done
    if daemon_alive; then
      echo "capture: the daemon (pid $daemon_pid) did not stop; ending it by pid" >&2
      kill -TERM "$daemon_pid" 2>/dev/null || true
      rc=1
    fi
  fi
  if [[ -n "$tmux_server" ]] && "${clean_env[@]}" "$tmux_bin" -L "$tmux_server" list-sessions >/dev/null 2>&1; then
    echo "capture: tmux server $tmux_server still had sessions; ending it" >&2
    "${clean_env[@]}" "$tmux_bin" -L "$tmux_server" kill-server >/dev/null 2>&1 || true
    rc=1
  fi
  return "$rc"
}

# marvel_start lays out the scratch tree, optionally with a managed bus, and
# starts the daemon on a socket under the scratch HOME.
marvel_start() {
  local with_bus=${1:-}
  local src=${CAPTURE_MARVEL_DIR:-}
  [[ -n "$src" && -d "$src" ]] || die "CAPTURE_MARVEL_DIR must name the directory the workflow fetched marvel into"
  local f
  for f in bin/marvel bin/simulator examples/mixed-adapters.toml examples/supervises.toml examples/review-team.toml scripts/scaler.lua; do
    [[ -f "$src/$f" ]] || die "$src/$f is missing"
  done
  tmux_bin=$(command -v tmux) || die "tmux is not on PATH"
  mkdir -p "$mw/bin" "$mw/examples" "$mw/scripts" "$mw/orig" "$scratch/pbin" "$scratch/t"
  cp "$src/bin/marvel" "$scratch/pbin/marvel"
  cp "$src/bin/simulator" "$mw/bin/simulator"
  cp "$src/examples/"*.toml "$mw/examples/"
  cp "$src/examples/"*.toml "$mw/orig/"
  cp "$src/scripts/scaler.lua" "$mw/scripts/scaler.lua"
  if [[ -n "$with_bus" ]]; then
    cp "$(command -v nats-server)" "$scratch/pbin/nats-server"
  fi
  chmod 755 "$scratch/pbin/"* "$mw/bin/simulator"
  mkdir -p "$(dirname "$sock")"
  chmod 700 "$scratch/h/.marvel" "$(dirname "$sock")"
  if [[ -n "$with_bus" ]]; then
    {
      echo "clusters:"
      echo "  - name: local"
      echo "    services:"
      echo "      - name: bus"
      echo "        class: message-bus"
      echo "        provider: nats-server"
      echo "        mode: managed"
      echo "        listen: 127.0.0.1:47222"
      echo "current_cluster: local"
    } >"$scratch/h/.marvel/config.yaml"
  fi
  clean_env=(env -i
    "HOME=$scratch/h"
    "TMPDIR=$scratch/tmp"
    "TMUX_TMPDIR=$scratch/t"
    "LANG=C"
    "TERM=xterm-256color"
    "PATH=$scratch/pbin:$(dirname "$tmux_bin"):/usr/bin:/bin")
  tmux_server=$(bounded 10 m config tmux-server) || die "cannot read the tmux server name"
  [[ -n "$tmux_server" ]] || die "the tmux server name is empty"
  [[ "$sock" == "$scratch"/* ]] || die "the socket $sock is not under $scratch"
  [[ ! -e "$sock" ]] || die "the socket $sock already exists"
  (cd "$mw" && exec "${clean_env[@]}" "$scratch/pbin/marvel" daemon --socket "$sock") >"$scratch/daemon.out" 2>&1 &
  daemon_pid=$!
  local end=$((SECONDS + 30))
  until bounded 5 m reap >/dev/null 2>&1; do
    daemon_alive || die "the daemon exited; see daemon.out: $(tail -n 5 "$scratch/daemon.out")"
    ((SECONDS < end)) || die "the daemon was not up within 30s"
    sleep 0.3
  done
}

# mbeat prints one "$ marvel ..." line, what the command printed with the scratch
# socket path written as a label, and its exit status.
mbeat() {
  local out rc=0
  printf '$ marvel %s\n' "$*"
  out=$(bounded 60 m "$@" 2>&1) || rc=$?
  printf '%s\n' "${out//"$sock"/<scratch-socket>}"
  echo "exit: $rc"
  echo
}

capture_manifest_refused() {
  marvel_start
  echo "# apply a manifest whose harnesses are not installed on this machine"
  mbeat work examples/mixed-adapters.toml
  echo "# nothing was started"
  mbeat get sessions
}

capture_supervises() {
  marvel_start bus
  echo "# the manifest runs claude, which this machine does not have, so the run uses a copy: only each role's image and command lines differ"
  python3 -I "$repo/scripts/simulator_swap.py" "$mw/orig/supervises.toml" >"$mw/examples/supervises.toml.new"
  mv "$mw/examples/supervises.toml.new" "$mw/examples/supervises.toml"
  echo '$ diff orig/supervises.toml examples/supervises.toml'
  (cd "$mw" && diff orig/supervises.toml examples/supervises.toml) || true
  echo
  echo "# apply the three teams"
  mbeat work examples/supervises.toml
  sleep 5
  echo "# the sessions of the three teams"
  mbeat get sessions --columns team,role,name,state
  echo "# the role inboxes marvel put in the broker's config for the supervisor and the two teams it names"
  echo "\$ grep -ho 'agent\\.ws1\\.[a-z]*\\.role\\.[a-z]*\\.inbox' <broker-config>/*.conf | sort -u"
  local conf conf_dir
  conf=$(find "$scratch/h/.marvel" -name authorization.conf -print -quit)
  [[ -n "$conf" ]] || die "marvel rendered no authorization.conf under the scratch home"
  conf_dir=$(dirname "$conf")
  grep -ho 'agent\.ws1\.[a-z]*\.role\.[a-z]*\.inbox' "$conf_dir"/*.conf | sort -u
  echo
}

capture_review_team() {
  marvel_start
  echo "# apply the review team: three reviewers, an architect and a supervisor"
  mbeat work examples/review-team.toml
  sleep 6
  echo "# the sessions"
  mbeat get sessions --columns team,role,name,state,health
}

body="$scratch/transcript.txt"

capture_two_seats() {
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
}

capture_blocked_on_me() {
  echo "# a reviewer and a builder start and stay up, reading nothing"
  hold_shim demo-reviewer-g1-0 7
  hold_shim demo-builder-g1-0 8
  wait_live demo-reviewer-g1-0
  wait_live demo-builder-g1-0
  echo "# alice sends the reviewer one request and the builder two"
  beat alice send_message '{"to":"agent://demo/demo-reviewer-g1-0","workspace":"demo","cold":true,"performative":"REQUEST","text":"Review the staging change before the freeze."}'
  beat alice send_message '{"to":"agent://demo/demo-builder-g1-0","workspace":"demo","cold":true,"performative":"REQUEST","text":"Rebuild the staging image."}'
  beat alice send_message '{"to":"agent://demo/demo-builder-g1-0","workspace":"demo","cold":true,"performative":"REQUEST","text":"Then tag it for the freeze."}'
  echo "# what is waiting, per seat"
  cli unread
  echo "# the same, one line per role"
  cli unread --by-role
}

capture_ask_outlived() {
  echo "# bob starts and stops: the seat that will own the question is gone before it is asked"
  beat bob set_presence '{"state":"idle"}'
  echo "# alice asks bob, and her own shim ends with the call"
  beat alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Deploy to staging now, or wait for the freeze to lift?"}'
  ask_id=$(last_field message_id)
  echo "# no shim is running for either seat; the ledger reader makes one pass"
  cli ask-reader --once
  echo "# the ask, by its message id"
  cli asks --id "$ask_id"
}

capture_ask_ledger() {
  echo "# alice asks bob and carol one question each"
  beat alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Deploy to staging now, or wait for the freeze to lift?"}'
  first_id=$(last_field message_id)
  beat alice send_message '{"to":"agent://demo/carol","workspace":"demo","cold":true,"performative":"REQUEST","text":"Which image should the freeze tag?"}'
  echo "# bob reads his question and answers it"
  beat bob wait_for_message '{"max":1}'
  beat bob send_message "{\"to\":\"agent://demo/alice\",\"workspace\":\"demo\",\"cold\":true,\"performative\":\"INFORM\",\"in_reply_to\":\"$first_id\",\"text\":\"Wait. The freeze lifts at 14:00.\"}"
  echo "# carol has not answered; the ledger reader makes one pass"
  cli ask-reader --once
  echo "# the ledger"
  cli asks
}

capture_mixed_fleet() {
  echo "# three seats start and stay up"
  hold_shim demo-writer-g1-0 7
  hold_shim demo-scribe-g1-0 8
  hold_shim demo-courier-g1-0 9
  wait_live demo-writer-g1-0
  wait_live demo-scribe-g1-0
  wait_live demo-courier-g1-0
  echo "# the roster with every seat able to receive"
  beat alice list_roster '{}'
  echo "# the courier's inbox durable is removed from the bus"
  local names durable
  names=$(env -i HOME="$scratch/h" TMPDIR="$scratch/tmp" PATH="$PATH" nats --server "$nats_url" consumer ls AGENT_INBOX --names)
  durable=$(printf '%s\n' "$names" | grep -F "mcp_demo-courier-g1-0_" | head -n 1)
  [[ -n "$durable" ]] || die "the courier has no durable to remove"
  printf '$ nats --server %s consumer rm AGENT_INBOX %s --force\n' "$nats_url" "$durable"
  env -i HOME="$scratch/h" TMPDIR="$scratch/tmp" PATH="$PATH" nats --server "$nats_url" consumer rm AGENT_INBOX "$durable" --force 2>&1
  echo
  echo "# the roster again"
  beat alice list_roster '{}'
}

capture_relay_refused() {
  # The shim finds asks.jsonl under HOME, which is a scratch directory, so the
  # ask below cannot be on record. Check that before the send, and say which.
  local asks_file="$scratch/h/.director/state/asks.jsonl"
  if [[ ! -e "$asks_file" ]]; then
    echo "# the scratch asks.jsonl is absent"
  elif [[ ! -s "$asks_file" ]]; then
    echo "# the scratch asks.jsonl is empty"
  else
    die "the scratch asks.jsonl is not empty"
  fi
  echo "# alice sends bob a relay that names an ask the shim has no record of (I-0 is a placeholder in the shim's required format, not a real ask)"
  shim_cluster=scratch
  allow_error=1
  beat alice send_message '{"to":"agent://demo/bob","workspace":"demo","cold":true,"performative":"REQUEST","text":"Relay the freeze notice to bob.","ask":"I-0"}'
  allow_error=""
  audit_seq=$(sed -n 's/.*recorded agent\.audit seq \([0-9][0-9]*\) on cluster.*/\1/p' "$scratch/last.out" | head -n 1)
  [[ -n "$audit_seq" ]] || die "the refusal names no audit sequence"
  echo "# the audit record of that refusal, by the sequence the refusal printed"
  beat alice audit_lookup "{\"cluster\":\"scratch\",\"seq\":$audit_seq}"
  shim_cluster=""
}

case "$name" in
  two-seats)
    command_line="director-mcp --preflight, then send_message as alice and wait_for_message as bob, on a scratch bus"
    run=capture_two_seats ;;
  blocked-on-me)
    command_line="director-mcp unread, then director-mcp unread --by-role, after three send_message calls to two live seats on a scratch bus"
    run=capture_blocked_on_me ;;
  ask-outlived)
    command_line="send_message as alice, then director-mcp ask-reader --once and director-mcp asks --id <message_id>, with no shim running, on a scratch bus"
    run=capture_ask_outlived ;;
  ask-ledger)
    command_line="director-mcp ask-reader --once, then director-mcp asks, after one answered ask and one open ask, on a scratch bus"
    run=capture_ask_ledger ;;
  mixed-fleet)
    command_line="list_roster as alice, before and after one seat's inbox durable is removed, on a scratch bus"
    run=capture_mixed_fleet ;;
  relay-refused)
    command_line="send_message with ask I-0, which is not recorded, then audit_lookup on the audit sequence of the refusal, on a scratch bus"
    run=capture_relay_refused ;;
  manifest-refused)
    command_line="marvel work examples/mixed-adapters.toml, with claude, codex and opencode not installed, then marvel get sessions, on a scratch marvel daemon"
    run=capture_manifest_refused ;;
  supervises)
    command_line="marvel work examples/supervises.toml, run on a copy whose runtime image and command name the marvel simulator, on a scratch marvel daemon with a managed bus"
    run=capture_supervises ;;
  review-team)
    command_line="marvel work examples/review-team.toml, then marvel get sessions, on a scratch marvel daemon running the marvel simulator"
    run=capture_review_team ;;
esac

"$run" >"$body"

# Nothing from the recording host may stay in the transcript.
sed -i "s|$scratch|<scratch>|g" "$body"
# A roster row names the machine it runs on (runner name and machine id) in its pidspace value.
sed -i 's/"pidspace": "[^"]*"/"pidspace": "<pidspace>"/' "$body"

mkdir -p "$repo/transcripts"
{
  echo "# command: $command_line"
  echo "# date: $(date -u +%F)"
  echo "# commit: $commit"
  echo
  cat "$body"
} >"$repo/transcripts/$name.txt"
echo "capture: wrote transcripts/$name.txt" >&2
