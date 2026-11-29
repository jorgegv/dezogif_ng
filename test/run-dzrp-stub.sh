#!/usr/bin/env bash
#
# The DZRP conformance suite, pointed at OUR OWN STUB.
#
# Invoked by `make test-dzrp-stub`. Eight headless jnext runs with the WiFi ROM
# installed as the Multiface ROM and an emulated M1 button press to bring the
# debugger up, with a TCP client talking to the emulated ESP-01.
#
# WHY THIS IS THE STRONGEST CHECK IN THE REPOSITORY. Everything else judges a
# proxy: `make test` compares pixels, `make test-mfselect` compares files on an
# SD image, `make test-esp` echoes bytes through a fixture that is not the
# debugger. This one sends DZRP commands to the debugger and reads its answers.
# Until it existed, the protocol — which is the entire deliverable — had never
# been exercised against our own code by anything.
#
# WHAT IT COVERS:
#
#   run 1
#     W1   the stub took the NMI, relocated MAIN, brought UART0 up at 115200,
#          and got AT+CIPMUX=1 / AT+CIPSERVER=1,11000 accepted — proven by the
#          port appearing, which nothing else in this repository has ever shown
#     C1.. whatever the conformance suite then reports; its loopback sweep now
#          runs past jnext's 2048-byte `+IPD` split, so the transport's
#          reassembly across frames is covered (see doc/DZRP-TESTING.md)
#
#   run 2
#     W2   an UNPROMPTED notification aimed at a client that has gone leaves the
#          stub quiet and still serving, instead of parking on a TX timeout.
#          Its own run because it deliberately crashes the debuggee and because
#          its verdict is read off the stub's screen, which the suite repaints.
#
#   run 3
#     W3   THE NEGATIVE CONTROL FOR C10, and it is here for the same reason T3
#          is here for T4: without it, "C10 passed" is not evidence that C10 can
#          fail. The identical setup runs with the CMD_CONTINUE alone removed
#          (--no-continue), and C10 must go RED. If it stays green, C10 is
#          measuring something other than the resume — a green check that
#          cannot reach its own failing case is the mistake ERRORS.md already
#          records twice.
#
#   run 4
#     W4   TWO COMMANDS ARRIVING BACK TO BACK ARE BOTH ANSWERED. One of them
#          used to be destroyed by the wait for AT+CIPSEND's prompt, which
#          skipped it exactly as it skips the module's unsolicited lines — no
#          error, nothing sent, the client waiting for ever (issue #11). It
#          asserts its own precondition from the module's log, the way W2 does:
#          two +IPD frames really were emitted with nothing sent between them.
#          The same defect's OTHER window, the wait for SEND OK, is
#          unreachable here because jnext answers instantly; that one is
#          hardware bench H3.
#
#   run 5
#     W5   A COMMAND SPLIT ACROSS +IPD FRAMES IS ANSWERED ON ITS OWN
#          CONNECTION, WITH ITS OWN PAYLOAD (issue #13). cmd_get_tbblue_reg,
#          cmd_set_breakpoints and cmd_restore_mem all send their response
#          header BEFORE reading payload, so a second client speaking in that
#          window used to supply the missing bytes and receive the reply. Its
#          precondition — three frames, from two connections, in the order that
#          makes the collision — is asserted from the module's log, as W4's is.
#          Its contamination guard is TWO-SIDED, unlike W2's, W3's and W4's, it
#          KEEPS ITS LOG when it fails, and it NAMES the race collapsing (15/6/1
#          or 15/7 instead of 6/15/1) with the framing latency that caused it.
#          All three are because it is the one check here with a history of
#          failing intermittently, and every one of those reds used to read "the
#          precondition never happened". SINCE 2026-11-29 (issue #49) THE
#          STAGING IS NO LONGER A RACE: the fixture is handed this run's jnext
#          log and waits for each write to be framed before making the next, so
#          the 6/15/1 shape is produced by construction rather than by an 8 ms
#          sleep against a wire whose drain follows host load. The retry it used
#          to carry (W5_TRIES) is gone with the race. See run 5.
#
#   run 6
#     W6   AN M1 PRESS WHILE THE DEBUGGER IS STOPPED LEAVES THE DEBUGGEE'S
#          SAVED SLOT-7 BANK ALONE (issue #26). The entry path used to save the
#          bank it found on every press, and while the debugger executes that
#          bank is its own — so the next CMD_CONTINUE would have paged the
#          debugger into the debuggee's slot 7.
#   run 7
#     W8   A FREELY RUNNING DEBUGGEE IS STOPPED FROM THE PC — milestone M2's
#          acceptance criterion, and the thing dezogif has never been able to do.
#          THIS fixture installs a two-instruction Copper list itself, as a
#          Copper-using program does — which is why W8 cannot see whether the
#          DEBUGGER installed one, and why run 10 exists. It is resumed
#          with NO temporary breakpoint (so nothing the debugger planted can
#          bring it back), left running, and then paused with CMD_PAUSE. Its own
#          run 8 is the CONTROL: identical up to the pause, which is withheld,
#          and nothing may come back — without it a green W8 is not evidence that
#          the PAUSE caused the break. Same argument as W3 for C10.
#          THE VERDICT IS CMD_GET_REGISTERS, NOT THE NOTIFICATION. NTF_PAUSE
#          carries the address of the BREAKPOINT that stopped the program, which
#          a manual break does not have (mf.asm passes `ld hl,0`), so those bytes
#          are 0x0000 by design on every remote. Asserting they were the PC is
#          what made this a standing red for a day; see pause-running.py.
#     W11  THE SAME PAUSE ANSWERS CMD_PAUSE BEFORE IT SENDS NTF_PAUSE (issue
#          #48). DZRP 2.2: "The notification must be sent AFTER the CMD_PAUSE
#          response." Until #48 the stub sent them the other way round. Rides on
#          W8's run; the client observes which arrived first.
#     W12  THE SAME PAUSE TAKES THE STEP'S TEMPORARIES OUT (issue #45). The
#          CMD_CONTINUE plants one temporary breakpoint where the spin can never
#          reach it — so W8's premise holds — over a seeded byte, which must read
#          back after the break instead of 0xC7. Rides on W8's run too.
#   run 9
#     W9   THE SAME PAUSE, WITH THE DEBUGGEE HOLDING THE OTHER UART'S SELECT
#          (issue #42). The fixture's last act before it spins is a write to
#          port 0x153B selecting the Raspberry Pi header's UART — a channel this
#          build does not own and is not using, so nothing is contended. 0x153B
#          is a shared POINTER: it decides which UART every access to 0x133B,
#          0x143B and 0x163B refers to (ports.txt:370), so before the fix the
#          poll's status read was about the debuggee's channel and CMD_PAUSE
#          could never break in — silently, with the stub otherwise healthy.
#          W8 IS ITS CONTROL and no separate run is needed: same client, same
#          fixture, same ROM, one env var apart. A red W8 makes the pair prove
#          nothing, which W9's own verdict says rather than assumes.
#
#   run 10
#     W10  A DEBUGGEE THAT INSTALLS NOTHING IS STILL STOPPED FROM THE PC — the
#          only check anywhere that can see WHO installed the Copper list. Since
#          2026-08-15 the DEBUGGER installs one, at cmd_init on a first attach,
#          so an ordinary program is breakable with no source change at all
#          (doc/ASYNCHRONOUS-BREAK-DESIGN.md §0.1). W8's fixture arms the Copper
#          itself and is therefore green either way; W10's is THREE BYTES,
#          `di : jr $`, with no NR 0x06 gate and no list, so the only thing that
#          can raise a Multiface NMI 50 times a second is the list cmd_init
#          armed. IT NEEDS ITS OWN EMULATOR RUN, and that is not tidiness: the
#          Copper outlives the program that wrote the list — the whole premise of
#          the feature — so a W10 sharing a machine with W8 would break in off
#          W8's fixture's list and pass for the wrong reason. The fixture's shape
#          is asserted from the client's own FIXTURE line, because "the env var
#          was set" is not evidence that it was honoured.
#
#   run 11
#     W13  A RE-ATTACH'S CMD_INIT AS THE POLL'S WAKING COMMAND LEAVES prgm_state
#          AT PRGM_LOADING (issue #48). The poll path runs the waking command
#          before it notifies, so the NTF_PAUSE must not write PRGM_STOPPED over
#          what cmd_init set, or the next CMD_CONTINUE skips its "loading
#          finished" branch. Read out of MAIN_BANK through the slot-5 borrow,
#          at the address the label table gives.
#
#     W14  THE SAME DEBUGGEE, RESUMED AND WOKEN AGAIN BY A CMD_LOOPBACK, LEAVES
#          NOTHING WRITTEN ABOVE debug_stack.top (review of #48). The poll path
#          runs the waking command through cmd_one_ended, one return address
#          deeper than cmd_loop; cmd_loopback leaves by `pop af` and main_loop
#          then ran two bytes high, pushing its frame over the word AT
#          debug_stack.top. Four bytes there are seeded and must survive. Rides
#          on W13's run, as W7 rides on W6's press.
#
#     W7   THE SAME PRESS LEAVES backup.speed AND backup.io_next_reg ALONE
#          (issue #37) — the same defect two bytes along, saved two and eleven
#          instructions later by the same path, so a press while stopped handed
#          the debuggee back 28 MHz. One press serves both: W6 reads its subject
#          through CMD_GET_REGISTERS and W7 reads its own out of MAIN_BANK
#          through a borrowed MMU slot, because DZRP reports neither the turbo
#          mode nor the NextREG latch.
#
# WHAT IT DOES NOT COVER. Real hardware, where the ESP has to be associated
# first and answers at whatever baud it was last left at (doc/WIFI-SETUP.md).
# W2's CMD_CONTINUE is NOT evidence about the return path: it resumes zeroed
# registers on purpose, which is a crash. C10/C11 in run 1 are where the resume
# is actually tested, against a debuggee this suite loads itself.
#
# Environment (all set by the Makefile, all overridable):
#   JNEXT         path to the jnext binary
#   SD_IMAGE      reference SD card image; NEVER written, only copied
#   OUT           build directory
#   ROM           our WiFi-mode enNextMf.rom
#   DZRP_ARGS     extra arguments for conformance.py
#   DZRP_TIMEOUT  per-command timeout for conformance.py

set -euo pipefail

# ---------------------------------------------------------------------------
# SERIALISE BENCH RUNS ACROSS PROCESSES.
#
# The pre-flight further down refuses to START when something is already
# listening on our port. That is necessary and not sufficient, and the gap is
# the dangerous direction: once OUR jnext has bound the port, ANOTHER bench
# run's client connects to OUR stub, and both runs then report each other's
# traffic as their own.
#
# Measured on 2026-08-05, with several agents working in parallel: a W2 log
# that should carry exactly 2 client connections carried 14, and four jnext
# processes were alive at once. It cost a spurious W2 failure, an
# AT+CIPSERVER that could not bind mid-script, and a conformance run aimed at
# CSpect that was partly answered by our own stub — the last one detectable
# only because C1 reported `dezogif v2.2.1`.
#
# THE FAILURES GO BOTH WAYS, which is why this is a mutex and not a louder
# warning: a contaminated run can just as easily come out GREEN, with the
# checks answered by somebody else's healthy stub. A green light nobody can
# trust is worse than a red one.
#
# flock is advisory and process-scoped, so it serialises every cooperating
# bench without any of them needing to know about the others. The lock lives
# on $HOME (real disk) rather than /tmp, which is tmpfs on this machine.
# ---------------------------------------------------------------------------
BENCH_LOCK=${BENCH_LOCK:-$HOME/tmp/dezogif_ng-bench.lock}
if [ -z "${BENCH_LOCK_HELD:-}" ] && command -v flock >/dev/null 2>&1; then
    mkdir -p "$(dirname "$BENCH_LOCK")"
    export BENCH_LOCK_HELD=1
    exec flock "$BENCH_LOCK" "$0" "$@"
fi

JNEXT=${JNEXT:-$HOME/src/spectrum/jnext/build/gui-release/jnext}
SD_IMAGE=${SD_IMAGE:-$HOME/.jnext/sdcard/cspect-next-1gb-fixed.img}
OUT=${OUT:-build}
ROM=${ROM:-$OUT/enNextMf-wifi.rom}
DZRP_ARGS=${DZRP_ARGS:-}

# The assembler's label table (--lstlab), for W7 alone. backup.speed and
# backup.io_next_reg move with every change to the debugger's data, so their
# addresses are read out of the build that is about to run rather than written
# down here: a constant would go stale in silence and point W7 at some
# neighbouring byte nothing ever writes, which is a check that cannot fail.
# Derived from the ROM's own name, so a probe ROM brings its own table.
LIST=${LIST:-$OUT/$(basename "$ROM" .rom | sed 's/^enNextMf/dezogif/').list}

# Must match ESP_SERVER_PORT in src/transport_esp.asm. DeZog's `cspect` default.
PORT=11000

# NextZXOS needs ~900 frames to reach the welcome screen; the button is pressed
# there, exactly as run-headless.sh's T6 does.
BOOT_FRAMES=900

# A backstop only. The run is ended by killing jnext once the suite is done, so
# this just has to outlast the suite; the wall-clock guard below is the real
# bound.
EXIT_FRAMES=200000

# THE SCREENSHOT IS TAKEN EARLY, AND THAT IS MEASURED RATHER THAN TIDY. Once
# DZRP traffic is flowing the emulator's frame rate collapses — the ESP UART
# adapter is ticked per Z80 instruction while it has anything to pace, and the
# debugger runs at 28 MHz — so a capture at frame 1200 was never reached inside
# the suite's ~25 s, while one at 1000 lands every time. It may therefore catch
# cmd_init's repaint of the UI in progress; it is a diagnostic, not an
# assertion, and the assertions are all on bytes.
SHOT_FRAMES=1100

# Wall-clock guards.
RUN_TIMEOUT=600
LISTEN_TIMEOUT=60

# Shared jnext teardown — issue #17. Defines functions and nothing else, so it
# cannot disturb the `set -euo pipefail` above or the traps below.
# shellcheck source=test/bench-jnext.sh
. "$(dirname "$0")/bench-jnext.sh"

MF_ROM_PATH='::/machines/next/enNextMf.rom'
CONFORMANCE=$(dirname "$0")/dzrp/conformance.py
ORPHAN=$(dirname "$0")/dzrp/orphan-notify.py
QUEUED=$(dirname "$0")/dzrp/queued-commands.py
SPLIT=$(dirname "$0")/dzrp/split-command.py
NMI_STOPPED=$(dirname "$0")/dzrp/nmi-while-stopped.py
PAUSE_RUNNING=$(dirname "$0")/dzrp/pause-running.py

# W6's second M1 press, in frames after the first.
#
# THIS IS A MARGIN, NOT A GUARANTEE, AND THE FIRST VERSION TREATED IT AS ONE.
# The press has to land after CMD_SET_SLOT has taken effect. At 600 frames that
# held, but only just: measured across two runs of the identical script on an
# idle machine, the gap between the reply to the "before" CMD_GET_REGISTERS and
# the press was 149 ms in one and 2 ms in the other. Inverted, CMD_SET_SLOT
# would overwrite whatever a corrupting press had just written, no further press
# would remain to observe, and W6 would report before=30 after=30 — GREEN, on a
# broken ROM. Found by review, by measuring rather than by reading.
#
# So two things changed. The margin is wider, and there is no cost to that:
# EXIT_FRAMES is a backstop, the run ends when the bench kills jnext, and the
# client is idle while these frames elapse, so the emulator runs at its
# unloaded rate. And the ordering is now ASSERTED from the log below, so if the
# margin is ever lost anyway the run fails RED as a precondition rather than
# passing.
# Overridable so the precondition's own control is re-runnable by anyone rather
# than being a story about a scratch tree, which is the seam the IP_MAX /
# RX_WAIT / LINK_IDS family already uses. `SECOND_NMI_FRAMES=901
# make test-dzrp-stub` puts the press before the client has said anything and
# W6 must go RED on the precondition, not green.
SECOND_NMI_FRAMES=${SECOND_NMI_FRAMES:-$((BOOT_FRAMES + 3000))}

# How many commands run 6's client sends before it arms — CMD_INIT, the
# CMD_SET_SLOT that puts a known bank in slot 7, the CMD_GET_REGISTERS that
# proves it took, and the six of W7's "before" borrow (a CMD_GET_REGISTERS to
# learn the slot, CMD_SET_SLOT, a CMD_GET_REGISTERS asserting the borrow took,
# two CMD_READ_MEMs, CMD_SET_SLOT back). Every
# one must have reached the module before the press, or the press raced the
# setup and neither check judged anything — see the assertion below.
W6_SETUP_FRAMES=9

# Longer than the suite's own 5 s default. The loopback sweep now goes to 4096
# bytes, which is ~8 KB over a 115200 link plus seventeen AT+CIPSEND round
# trips, and the emulator does not run that at wall-clock speed.
DZRP_TIMEOUT=${DZRP_TIMEOUT:-25}

# W3's control waits only for a notification that must never come, so it does
# not need the sweep's headroom. Shorter is safe here in a way it is not
# elsewhere: the control's verdict is "C10 went red", and C10 goes red on the
# missing notification whatever the wait was.
CONTROL_TIMEOUT=${CONTROL_TIMEOUT:-10}

# Seconds between the listener appearing and the first client connecting. See
# the note in start_stub; test/run-tx-patience.sh uses the same value for the
# same reason.
SETTLE=${SETTLE:-2}

# THE PORT W5's FIXTURE DIALS, WHICH IS NORMALLY THE ONE THE STUB IS LISTENING
# ON. It is overridable so that W5's two-sided contamination guard has a
# RE-RUNNABLE red: point the fixture somewhere else and its connections land in
# somebody else's log instead of ours, which is exactly the state the deficit
# arm exists to name. `W5_CLIENT_PORT=11009 test/run-dzrp-stub.sh` stages it.
#
# A bench seam, not one of the IP_MAX / RX_WAIT / LINK_IDS build-constant
# family — no probe ROM is built — but it is there for their reason, which this
# project has paid for repeatedly: a red nobody can re-run is a story about a
# scratch tree.
W5_CLIENT_PORT=${W5_CLIENT_PORT:-$PORT}

# W5_ONLY=1 RUNS RUN 5 AND NOTHING ELSE — a bench seam, added with issue #49
# for two jobs the full bench cannot do cheaply. MEASURING THE STAGING: W5 is
# one emulator run of ~20 s, against a full bench of many minutes, so "does it
# stage every time" can be asked a dozen times instead of twice. AND RED-FIRST
# AGAINST AN OLD ROM: a ROM from before issue #13's fix also predates the labels
# W7, W13 and W14 look up in $LIST, so the full bench dies at pre-flight on it
# before W5 is ever reached. W5 needs no label, so this mode skips the lookups
# along with the runs that need them. It changes nothing about how W5 itself is
# staged or judged, and the target `make test-dzrp-stub` never sets it.
W5_ONLY=${W5_ONLY:-0}

# W5_TRIES IS GONE (issue #49, 2026-11-29). It re-ran W5's whole emulator run
# up to three times when the wall-clock fixture lost its race; the fixture now
# paces its writes on the module's own framing lines, so there is no race left
# to retry and a retry could only hide a regression in the pacing. See run 5.
# Setting it does nothing.

log()  { printf '%s\n' "$*"; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# label_addr <label table> <name> — one symbol's address, or nothing and a
# non-zero status. sjasmplus writes `0xFCAE   backup.speed`, name last; some
# entries carry an `X` between the two, so the name is matched on $NF rather
# than on a column number.
label_addr() {
    awk -v want="$2" '
        $NF == want && $1 ~ /^0x[0-9A-Fa-f]+$/ { print $1; found = 1; exit }
        END { exit !found }
    ' "$1"
}

# --- pre-flight ------------------------------------------------------------

[ -x "$JNEXT" ]      || die "jnext binary not found or not executable: $JNEXT"
[ -f "$SD_IMAGE" ]   || die "SD card image not found: $SD_IMAGE"
[ -f "$ROM" ]        || die "WiFi ROM not built: $ROM (run 'make mf-rom-wifi')"
[ -f "$CONFORMANCE" ]|| die "conformance suite not found: $CONFORMANCE"
[ -f "$ORPHAN" ]     || die "W2 fixture not found: $ORPHAN"
[ -f "$QUEUED" ]     || die "W4 fixture not found: $QUEUED"
[ -f "$SPLIT" ]      || die "W5 fixture not found: $SPLIT"
[ -f "$NMI_STOPPED" ]|| die "W6/W7 fixture not found: $NMI_STOPPED"
[ -f "$PAUSE_RUNNING" ] || die "W8 fixture not found: $PAUSE_RUNNING"
if [ "$W5_ONLY" != 1 ]; then   # W5 needs no label; see W5_ONLY
[ -f "$LIST" ]       || die "label table not found: $LIST (W7 needs it to locate its bytes)"
BACKUP_SPEED_ADDR=$(label_addr "$LIST" backup.speed) \
    || die "no backup.speed in $LIST — W7 cannot locate the byte it judges"
BACKUP_IO_NEXT_REG_ADDR=$(label_addr "$LIST" backup.io_next_reg) \
    || die "no backup.io_next_reg in $LIST — W7 cannot locate the byte it judges"
PRGM_STATE_ADDR=$(label_addr "$LIST" prgm_state) \
    || die "no prgm_state in $LIST — W13 cannot locate the byte it judges"
STACK_TOP_ADDR=$(label_addr "$LIST" debug_stack.top) \
    || die "no debug_stack.top in $LIST — W14 cannot locate the bytes it judges"
fi
python3 -c 'import PIL' 2>/dev/null || die "python3 Pillow is required for W2's screen check"
command -v mcopy >/dev/null || die "mtools (mcopy) is required to install the ROM into the SD image"

# The ROM must really be the WiFi one. Installing the UART build here would
# produce a run that boots, takes the NMI, paints its UI and then listens on
# nothing — and the failure would look like a transport bug rather than the
# wrong file. The magic string at the fixed offset is exactly what issue #4 put
# there to answer this question.
variant=$(dd if="$ROM" bs=1 skip=8160 count=19 2>/dev/null | tr -d '\0')
[ "${variant#DeZoGiFnG_WIFI_}" != "$variant" ] \
    || die "$ROM does not identify itself as a WiFi build (magic: '$variant')"

bench_jnext_supports "$JNEXT" '--esp-listen-address' \
    || die "this jnext has no --esp-listen-address (need >= 0.99.118); rebuild it"
bench_jnext_supports "$JNEXT" '--delayed-nmi' \
    || die "this jnext has no --delayed-nmi (need >= 0.99.118); rebuild it"

# A port already in use would make the suite talk to somebody else's listener
# and report the results as ours.
if command -v ss >/dev/null 2>&1; then
    # `grep -c` and not `-q`. -q exits at its first match, and the SIGPIPE that
    # would give `ss` comes back as 141 under pipefail — which `!` then reads as
    # "free", starting a run against an occupied port. -c cannot do that: it must
    # read to EOF to count, so there is no early close to signal.
    # THE `|| true` IS FOR SOMETHING ELSE, and not for that: `grep -c` exits 1
    # when the count is 0, which is the ORDINARY case here.
    [ "$(ss -ltn 2>/dev/null | grep -cE "127\.0\.0\.1:$PORT\b" || true)" -eq 0 ] \
        || die "something is already listening on 127.0.0.1:$PORT — stop it first (CSpect, a stale jnext?)"
fi

part_lba=$(od -An -tu4 -j 454 -N 4 "$SD_IMAGE" | tr -d ' ')
[ -n "$part_lba" ] && [ "$part_lba" -gt 0 ] || die "cannot read partition table from $SD_IMAGE"
part_off=$((part_lba * 512))

mkdir -p "$OUT" "$OUT/screenshots"

# --- the run ---------------------------------------------------------------
#
# The reference image is never written. The working copy is reflinked where the
# filesystem supports it and DELETED on the way out either way: --reflink=auto
# falls back to a real copy silently, and abandoned gigabyte copies from bench
# runs are what filled a scratch filesystem and took a session's shell down on
# 2026-08-04.
#
# The trap is armed BEFORE the copy, because the copy is the slowest thing here
# and therefore the likeliest moment to be interrupted; jnext_pid is declared
# empty first so `set -u` cannot abort the handler before it reaches the rm.

sd=$OUT/sd-dzrp.img
jlog=$OUT/dzrp-stub.log
jlog2=$OUT/dzrp-stub-w2.log
jlog3=$OUT/dzrp-stub-w3.log
jlog4=$OUT/dzrp-stub-w4.log
jlog5=$OUT/dzrp-stub-w5.log
jlog6=$OUT/dzrp-stub-w6.log
jlog8=$OUT/dzrp-stub-w8.log
jlog8c=$OUT/dzrp-stub-w8c.log
jlog9=$OUT/dzrp-stub-w9.log
jlog10=$OUT/dzrp-stub-w10.log
jlog11=$OUT/dzrp-stub-w11.log
shot=$OUT/screenshots/dzrp-stub.png
shot2=$OUT/screenshots/dzrp-stub-w2.png
shot3=$OUT/screenshots/dzrp-stub-w3.png
shot4=$OUT/screenshots/dzrp-stub-w4.png
shot5=$OUT/screenshots/dzrp-stub-w5.png
shot6=$OUT/screenshots/dzrp-stub-w6.png
shot8=$OUT/screenshots/dzrp-stub-w8.png
shot8c=$OUT/screenshots/dzrp-stub-w8c.png
shot9=$OUT/screenshots/dzrp-stub-w9.png
shot10=$OUT/screenshots/dzrp-stub-w10.png
shot11=$OUT/screenshots/dzrp-stub-w11.png

jnext_pid=""
cleanup() {
    if [ -n "$jnext_pid" ] && kill -0 "$jnext_pid" 2>/dev/null; then
        kill "$jnext_pid" 2>/dev/null || true
        wait "$jnext_pid" 2>/dev/null || true
    fi
    # The image is unlinked BEFORE departure is confirmed, and that ordering is
    # deliberate: bench_await_departure can exit, and an exit that skipped this
    # would reintroduce the abandoned-gigabyte leak ERRORS.md records. An
    # emulator still holding the file keeps its blocks until it is killed, which
    # is exactly what the loud failure is telling a human to do.
    rm -f "$sd"
    # And only now is the lock safe to drop — issue #17.
    bench_await_departure "$sd"
}
trap cleanup EXIT
# A handler that only RETURNS does not stop a bash script — the shell defers
# the signal, runs the handler and carries on with the next line. These exit,
# and the EXIT trap above does the cleaning.
trap 'exit 130' INT
trap 'exit 143' TERM

cp --reflink=auto -f "$SD_IMAGE" "$sd"
mcopy -o -i "$sd@@$part_off" "$ROM" "$MF_ROM_PATH"

failures=0
pass() { printf 'PASS  %s\n' "$*"; }
fail() { printf 'FAIL  %s\n' "$*"; failures=$((failures + 1)); }

# stop_stub — end the emulator run and reap it, and REFUSE TO CONTINUE UNTIL THE
# EMULATOR IS ACTUALLY GONE.
#
# `jnext_pid` is the `timeout` WRAPPER's, so the wait below returns when the
# wrapper has gone and says nothing about jnext or about port 11000. See
# test/bench-jnext.sh for what that cost on 2026-08-05.
stop_stub() {
    if [ -n "$jnext_pid" ] && kill -0 "$jnext_pid" 2>/dev/null; then
        kill "$jnext_pid" 2>/dev/null || true
        wait "$jnext_pid" 2>/dev/null || true
    fi
    jnext_pid=""
    bench_await_departure "$sd"
}

# start_stub <logfile> <screenshot> — boot a Next with our WiFi ROM, press M1,
# and wait for the stub's own listener to appear. That wait is an ASSERTION, not
# a convenience: the port can only exist once the NMI was taken, MAIN was
# relocated into a RAM bank, UART0 came up at 115200, and AT+CIPMUX=1 and
# AT+CIPSERVER=1,<port> were both accepted — a chain in which every step gates
# the next. Returns non-zero if it never appears.
start_stub() {
    local logfile=$1 shotfile=$2 second_nmi=${3:-}
    rm -f "$shotfile"
    local -a extra_nmi=()
    # `warn` hides the platform category's "Delayed NMI button ... pressed"
    # line, which is INFO — and that line is W6's whole synchronisation and its
    # precondition. Measured, not assumed: with the bench's usual level the
    # first run reported 0 of 2 presses against a stub that had demonstrably
    # taken one. Raised only for the runs that schedule a second press, so
    # every other run's log stays as small as it was.
    local levels="warn,esp01=debug"
    if [ -n "$second_nmi" ]; then
        extra_nmi=(--delayed-nmi-frames "$second_nmi" nmi)
        levels="$levels,platform=info"
    fi

    # Per run, not only at pre-flight: a foreign listener appearing between two
    # of this script's own runs would answer the client we are about to start,
    # and a contaminated run can come out GREEN (issue #17).
    bench_require_port_free "$PORT" "before this run started"

    timeout "$RUN_TIMEOUT" "$JNEXT" \
        --headless --machine next \
        --sdcard "$sd" \
        --rtc "2026-01-01 12:00:00" \
        --log-level "$levels" \
        --esp --esp-listen-address 127.0.0.1 \
        --delayed-nmi-frames "$BOOT_FRAMES" nmi \
        "${extra_nmi[@]}" \
        --delayed-screenshot "$shotfile" --delayed-screenshot-frames "$SHOT_FRAMES" \
        --delayed-automatic-exit-frames "$EXIT_FRAMES" \
        >"$logfile" 2>&1 &
    jnext_pid=$!

    local i
    for i in $(seq $((LISTEN_TIMEOUT * 4))); do
        kill -0 "$jnext_pid" 2>/dev/null || return 1
        if python3 -c "
import socket, sys
s = socket.socket()
s.settimeout(0.2)
sys.exit(0 if s.connect_ex(('127.0.0.1', $PORT)) == 0 else 1)
" 2>/dev/null; then
            # THEN SETTLE, BEFORE ANY CLIENT SPEAKS. The port exists as soon as
            # AT+CIPSERVER is accepted, and the stub then sends AT+CIFSR and
            # scans its answer for OK. A client landing inside that scan puts
            # `<id>,CONNECT` and its own `+IPD` into it, and its first command
            # is lost — the stub is looking for a line that starts with '+',
            # which is the one case issue #11's fix deliberately cannot capture.
            #
            # This is issue #10's spurious W2, and it is not a guess: with this
            # settle the precondition arose in 6 runs of 6, and without it in 5
            # of 6 — the same shape ERRORS.md records for test-tx-patience,
            # which settles for the same reason. It is the bench declining to
            # race the stub, NOT the stub being fixed: the window is real and
            # closing it is bring-up's problem, not this script's.
            sleep "$SETTLE"
            return 0
        fi
        sleep 0.25
    done
    return 1
}

# bright_red <png> — how many pixels are EXACTLY bright red.
#
# The stub's UI is the only thing that puts bright red on the screen: ui.asm
# colours the bottom nine rows RED+BRIGHT and prints "Last Error: ..." there,
# and nothing else on that screen is red at all. Measured on a real capture,
# jnext renders non-bright components as 182 and bright ones as 255, and the
# border can only ever be non-bright — `out (BORDER),a` carries no bright bit —
# so a red border cannot be mistaken for an error line. Zero means the stub is
# reporting no fault.
bright_red() {
    python3 -c "
from PIL import Image
raw = Image.open('$1').convert('RGB').tobytes()
print(sum(1 for i in range(0, len(raw), 3)
          if raw[i] == 255 and raw[i+1] == 0 and raw[i+2] == 0))
"
}

if [ "$W5_ONLY" != 1 ]; then   # runs 1-4; see W5_ONLY

# ===========================================================================
# Run 1 — W1 and the conformance suite
# ===========================================================================

log "== run 1: booting a Next with our WiFi ROM installed, M1 at frame $BOOT_FRAMES"

if ! start_stub "$jlog" "$shot"; then
    log ""
    fail "W1 the stub never listened on 127.0.0.1:$PORT"
    log "Diagnosis:"
    log "  jnext log:   $jlog"
    log "  screenshot:  $shot  (the stub's own UI reports the last error it saw)"
    grep -iE 'esp01|at <-|at ->|error' "$jlog" | tail -30 | sed 's/^/  | /' || true
    exit 1
fi
pass "W1 the stub brought the ESP up and is listening on 127.0.0.1:$PORT"
log ""

# --expect-preamble none is an assertion this transport owes: the 0xA5 byte is
# required over serial and must be ABSENT over a socket, because DeZog's
# CSpectRemote — the client this transport is spoken to by — does not strip it.
# Reporting it instead of asserting it would leave the one thing MEMORY.md
# singles out about WiFi mode untested.
#
# --require CONTINUE,CLOSE because this stub implements both: were it ever to
# start refusing either command, the suite's partial-remote allowance would
# otherwise report that as UNSUPPORTED and pass. CLOSE is the same argument one
# command along — C15 is the only check that sends command 2, and talk() maps a
# remote that hangs up onto Unsupported, so a stub that started closing the
# socket on CMD_CLOSE would score UNSUP and this target would still exit 0.
#
# ADD_BREAKPOINT,REMOVE_BREAKPOINT for the same reason, and it is not
# hypothetical for them: refusing a breakpoint HONESTLY is precisely what C24
# and C25 assert (issue #41), and "refusing" it by dropping the connection is
# what talk() reads as a legitimate partial remote. Against this stub it is not
# one — the whole point is that a client is answered — so a regression that put
# 40/41 back where cmd_not_supported can reach them must be a red here rather
# than two UNSUP lines and exit 0.
set +e
python3 "$CONFORMANCE" --remote "tcp:127.0.0.1:$PORT" --expect-preamble none \
    --require CONTINUE,CLOSE,ADD_BREAKPOINT,REMOVE_BREAKPOINT \
    --timeout "$DZRP_TIMEOUT" $DZRP_ARGS
suite_rc=$?
set -e
[ "$suite_rc" -eq 0 ] || failures=$((failures + 1))

stop_stub

# ===========================================================================
# Run 2 — W2: an unprompted notification with the client gone
#
# Its own emulator run, for two reasons: it deliberately crashes the debuggee
# (see test/dzrp/orphan-notify.py), and its verdict is read off the stub's
# SCREEN, which the conformance suite would have repainted.
#
# WHAT A RED W2 MEANS, since the verdict line no longer says it: bright red on
# that screen is "Last Error: TX Timeout", and the way this run produces it is
# esp_conn_valid not being cleared when the peer went — so the stub addressed an
# AT+CIPSEND to a dead cid, got ERROR, waited for a '>' that could not come, and
# reported a fault on a machine with nothing wrong with it. Pre-fix: 824 pixels.
# MEMORY.md 2026-08-04 and 2026-08-05 carry the whole history.
# ===========================================================================

log ""
log "== run 2: an unprompted notification aimed at a client that has gone"

if ! start_stub "$jlog2" "$shot2"; then
    fail "W2 the stub never listened on 127.0.0.1:$PORT for the second run"
else
    set +e
    python3 "$ORPHAN"
    orphan_rc=$?
    set -e

    # Wait for the capture the verdict is read from. The frame budget is early
    # on purpose — see SHOT_FRAMES.
    for _ in $(seq 120); do
        [ -s "$shot2" ] && break
        kill -0 "$jnext_pid" 2>/dev/null || break
        sleep 0.5
    done
    stop_stub

    # CONTAMINATION CHECK, belt to the flock's braces. If another bench run's
    # client reached our stub, this run's verdict is worthless in EITHER
    # direction — the checks may have been answered by somebody else's healthy
    # stub, which comes out GREEN. orphan-notify.py makes exactly 2
    # connections; a few more is retry margin, and 14 was the observed
    # signature of a second agent's suite running at the same time.
    #
    # The recovery, which the one-line verdict below no longer spells out: re-run
    # with no other jnext alive (`pgrep -x jnext`, not `pgrep -f`, which matches
    # its own command line). The same applies to W3, W4 and W5.
    connects=$(grep -c "accepted as cid" "$jlog2" || true)

    # The precondition, asserted rather than assumed: the stub really did try to
    # send to a connection the module had already closed. Without this line the
    # rest of W2 would pass without having tested anything.
    # Either dash: jnext 1.1.63 (GH #382) turned the em dash in its log text into
    # a hyphen, and a pattern pinned to one silently never matches the other.
    refused=$(grep -cE "which is not open (—|-) answering ERROR" "$jlog2" || true)

    if [ "$connects" -gt 6 ]; then
        fail "W2 CONTAMINATED: $connects connections in $jlog2 where this fixture makes 2, so this verdict means nothing"
    elif [ "$refused" -lt 1 ]; then
        fail "W2 the precondition never happened: no AT+CIPSEND was refused in $jlog2, so nothing was tested"
    elif [ "$orphan_rc" -ne 0 ]; then
        fail "W2 the stub did not serve a client after the orphaned notification (see $jlog2)"
    elif [ ! -s "$shot2" ]; then
        fail "W2 no screenshot was written ($shot2), so the error area could not be checked"
    else
        red=$(bright_red "$shot2")
        if [ "$red" -gt 0 ]; then
            fail "W2 the stub reported a transport error after the orphaned notification ($red bright-red pixels of 'TX Timeout')"
        else
            pass "W2 an unprompted notification to a departed client ($refused AT+CIPSEND refused) leaves the stub quiet and still serving"
        fi
    fi
fi

# ===========================================================================
# Run 3 — W3: the negative control for C10
#
# C10 asserts that the debuggee ran. This run asserts that C10 NOTICES when it
# did not: the identical fixture is loaded and the registers are set exactly as
# before, and only the CMD_CONTINUE is withheld. C10 must go red.
#
# Its own emulator run because the control needs a stub that has not already
# been resumed, and a shorter --timeout because the only thing it waits for is
# a notification that must never arrive.
# ===========================================================================

log ""
log "== run 3: negative control — the same checks with no CMD_CONTINUE sent"

if ! start_stub "$jlog3" "$shot3"; then
    fail "W3 the stub never listened on 127.0.0.1:$PORT for the control run"
else
    set +e
    control_out=$(python3 "$CONFORMANCE" --remote "tcp:127.0.0.1:$PORT" \
        --expect-preamble none --only C10 --no-continue --timeout "$CONTROL_TIMEOUT" 2>&1)
    control_rc=$?
    set -e
    stop_stub
    printf '%s\n' "$control_out" | sed 's/^/  | /'

    # Same contamination check as W2, and it matters MORE here: this run's
    # expected verdict is a FAILURE, so a stub belonging to somebody else could
    # only make it redder, but a stub of ours reached by somebody else's client
    # could have been sent the CMD_CONTINUE this control withholds. The control
    # makes one connection and start_stub's port probe makes one more.
    w3_connects=$(grep -c "accepted as cid" "$jlog3" || true)

    if [ "$w3_connects" -gt 6 ]; then
        fail "W3 CONTAMINATED: $w3_connects connections in $jlog3 where this control makes 2, so it proves nothing"
    elif [ "$control_rc" -eq 0 ]; then
        fail "W3 the control PASSED with no CMD_CONTINUE sent: C10 is not measuring the resume"
    elif ! printf '%s' "$control_out" | grep -q '^FAIL  C10 '; then
        fail "W3 the control failed, but not at C10 — it never reached the check it controls"
    else
        pass "W3 with the CMD_CONTINUE withheld C10 goes red, so C10's green is about the resume"
    fi
fi

# ===========================================================================

# ===========================================================================
# Run 4 — W4: two commands queued back to back, both must be answered
#
# Its own emulator run because it needs a stub that has not been resumed or
# crashed by the runs above, and because its precondition is read out of a
# clean log.
# ===========================================================================

log ""
log "== run 4: two commands arriving back to back"

if ! start_stub "$jlog4" "$shot4"; then
    fail "W4 the stub never listened on 127.0.0.1:$PORT for the queued-command run"
else
    set +e
    queued_out=$(DZRP_PORT="$PORT" DZRP_TIMEOUT="$CONTROL_TIMEOUT" python3 "$QUEUED" 2>&1)
    queued_rc=$?
    set -e
    stop_stub
    printf '%s\n' "$queued_out" | sed 's/^/  | /'

    q_connects=$(grep -c "accepted as cid" "$jlog4" || true)

    # THE PRECONDITION, asserted from the module's own log rather than assumed:
    # two +IPD frames really were put on the wire with nothing sent between
    # them. Without this W4 passes vacuously whenever the client's two writes
    # happen not to collide — which is most of the reason a race makes a bad
    # test. `AT ->` is the module talking, `AT <-` is the stub.
    #
    # TWO LOG FORMATS, and the bench must read both. Before jnext 1.1.39 a frame
    # went out through the module's queue() and was logged as an `AT -> "...
    # +IPD,<cid>,<len>:..."` line. Since 1.1.39 (GH #327) it is pushed onto
    # the guest wire directly and the only trace is `+IPD framing <len> byte(s)
    # on cid <cid>`, so the old pattern matched nothing and W4, W5 and W6 failed
    # their preconditions on runs that had in fact staged.
    collided=$(grep -E 'AT (->|<-)|\+IPD framing [0-9]+ byte' "$jlog4" \
        | awk '/AT -> .*\+IPD,|\+IPD framing [0-9]+ byte/ { if (prev) { hit++ } ; prev = 1 ; next }
               { prev = 0 }
               END { print hit + 0 }')

    if [ "$q_connects" -gt 6 ]; then
        fail "W4 CONTAMINATED: $q_connects connections in $jlog4 where this fixture makes 3, so this verdict means nothing"
    elif [ "$collided" -lt 1 ]; then
        fail "W4 the precondition never happened: no two +IPD frames back to back in $jlog4, so nothing was tested"
    elif [ "$queued_rc" -ne 0 ]; then
        fail "W4 a command that arrived while the stub was answering another was LOST (issue #11); see $jlog4"
    else
        pass "W4 two commands queued back to back are both answered ($collided collision(s) in the module's log)"
    fi
fi

fi   # runs 1-4

# ===========================================================================
# Run 5 — W5: a command split across +IPD frames while a second client speaks
#
# Its own emulator run for W4's reasons: a stub that has not been resumed or
# crashed by the runs above, and a clean log to read the precondition from.
# ===========================================================================

# w5_split_shape <log> — "<A's cid>,<B's cid>" if the module really emitted the
# three frames this check needs, and nothing if it did not.
#
# THE PRECONDITION, from the module's own log rather than assumed: the three
# frames really were emitted, from two different connections, in the order that
# puts somebody else's command exactly where the split command's payload should
# have been.
#
# The lengths are the fixture's and must be read with it: 6 = a DZRP command
# header, 15 = the other client's whole CMD_LOOPBACK, 1 = the register number
# that was withheld. Change B_PAYLOAD in split-command.py and this has to change
# with it — which is the point of asserting the exact shape rather than "some
# frames interleaved".
w5_split_shape() {
    python3 - "$1" <<'EOF'
import re, sys
# Both jnext log formats; see W4's comment. Old: +IPD,<cid>,<len>. New:
# "+IPD framing <len> byte(s) on cid <cid>" — note the order is reversed.
frames = []
for m in re.finditer(r'\+IPD,(\d+),(\d+)|\+IPD framing (\d+) byte\(s\) on cid (\d+)',
                     open(sys.argv[1], errors='replace').read()):
    frames.append((int(m.group(1)), int(m.group(2))) if m.group(1)
                  else (int(m.group(4)), int(m.group(3))))
for i in range(len(frames) - 2):
    (c1, n1), (c2, n2), (c3, n3) = frames[i:i + 3]
    if (n1, n2, n3) == (6, 15, 1) and c1 == c3 and c2 != c1:
        print("%d,%d" % (c1, c2))
        break
else:
    print("")
EOF
}

# w5_collapsed_ms <log> — the milliseconds of busy wire that ate the split, if
# the trio came out 15/6/1 or 15/7, and nothing otherwise.
#
# WHEN THE PRECONDITION DOES NOT ARISE, NAME WHY — because "it never happened"
# is the message this check failed with three times and it sends the next reader
# hunting a ROM defect that is not there.
#
# OBSERVED 2026-08-11, not inferred: the trio comes out 15/6/1 instead of 6/15/1.
# jnext's frame_ipd() emits one chunk per quiet moment and scans connections in
# cid order, and split-command.py opens B first — so whenever A's 6-byte header
# and B's 15-byte command are BOTH buffered at one quiet moment, B is framed
# ahead of A's header and there is no split left to see. That needs the wire
# busy for longer than the fixture's 8 ms gap, so the latency since the stub
# last went quiet is what this measures: it is the number that discriminates,
# and counting failures is not.
#
# A BACKSTOP SINCE 2026-11-29 (issue #49). The fixture now paces its writes on
# the module's own framing lines, so the collapse this names cannot arise
# unless that pacing regresses — in which case this is still the line that
# says so. The "8 ms gap" above is the fixture as it was; it has no gap now.
w5_collapsed_ms() {
    python3 - "$1" <<'EOF'
import re, sys

stamp = re.compile(r'^\[(\d+):(\d+):(\d+)\.(\d+)\]')
ipd = re.compile(r'\+IPD,(\d+),(\d+)|\+IPD framing (\d+) byte\(s\) on cid (\d+)')

def when(line):
    m = stamp.match(line)
    if not m:
        return None
    h, mi, s, f = (int(x) for x in m.groups())
    return ((h * 60 + mi) * 60 + s) * 1000 + f

frames, quiet = [], None
for line in open(sys.argv[1], errors='replace'):
    t = when(line)
    if 'SEND OK' in line and t is not None:
        quiet = t
    m = ipd.search(line)
    if m:
        c, n = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        frames.append((int(c), int(n), t, quiet))

# TWO COLLAPSED SHAPES. 15/6/1 is the one observed in 2026-08. jnext 1.4.x
# also coalesces A's own two writes: A's header and A's last byte are both
# buffered before the quiet moment, so B's 15 is framed first and A's 6+1 come
# out as ONE 7-byte frame - 15/7, measured 2026-11-29 on every attempt of two
# full runs. Same collapse, same cause (the wire was busy longer than the
# fixture's 8 ms gap), so it is named the same way rather than reported as "the
# precondition never happened", which sends the reader hunting a ROM defect.
for i in range(len(frames) - 1):
    (c1, n1, t1, q1), (c2, n2, _, _) = frames[i:i + 2]
    n3, c3 = (frames[i + 2][1], frames[i + 2][0]) if i + 2 < len(frames) else (None, None)
    if (c1 != c2 and n1 == 15 and
            ((n2, n3) == (6, 1) and c2 == c3 or n2 == 7)):
        print("?" if t1 is None or q1 is None else str(t1 - q1))
        break
else:
    print("")
EOF
}

log ""
log "== run 5: a command split across frames while another connection speaks"

w5_fail=""
split_ok=""
split_collapsed=""
split_rc=0

# ONE ATTEMPT, BECAUSE THE STAGING IS NO LONGER A RACE (issue #49, 2026-11-29).
# The fixture paces its three writes on the module's own framing lines, read
# out of $jlog5 as jnext writes them: A's header must be logged as a 6-byte
# +IPD on A's cid before B writes, and B's command as a 15-byte one on B's cid
# before A sends its last byte. So a run that does not stage is no longer an
# expected event to be retried away — it is the fixture or the emulator doing
# something new, and it fails with the fixture's own reason in the `  | `
# block.
#
# THIS SUPERSEDES W5_TRIES, which re-ran the whole emulator up to three times
# when the wall-clock version of the fixture lost its race. That retry made the
# race HARMLESS without making it go away: it staged 8 of 28 attempts on one
# afternoon under jnext 1.4.1 and 0 of 9 under a review the same day, and a run
# failed whenever all three of its attempts collapsed. With nothing left to
# race, a retry could only hide a regression in the pacing, so it is gone
# rather than kept "to be safe".
#
# WHAT THIS DELIBERATELY DOES NOT DO IS WEAKEN THE ASSERTION. The shape is still
# judged by `w5_split_shape` on the run's own log, independently of the
# fixture's pacing, and the verdict below is unchanged.
if ! start_stub "$jlog5" "$shot5"; then
    # THIS ARM KEEPS ITS LOG TOO, and the first version of this work did not
    # — which made "W5 keeps its log when it fails" a claim the code did not
    # deliver, in the header comment and in CLAUDE.md, both unqualified. It
    # is also the arm whose log is most obviously worth reading: the listener
    # never appeared, and the only record of why is what jnext wrote on its
    # way there. The redirection creates the file the instant jnext is
    # forked, so the copy always succeeds — though an emulator that died
    # before writing anything leaves it empty, which is itself the answer to
    # "how far did it get". Measured: staged with a jnext that refuses to
    # start, 0 bytes.
    w5_fail="W5 the stub never listened on 127.0.0.1:$PORT for the split-command run"
else
    set +e
    split_out=$(DZRP_PORT="$W5_CLIENT_PORT" DZRP_TIMEOUT="$CONTROL_TIMEOUT" \
        DZRP_SPLIT_LOG="$jlog5" python3 "$SPLIT" 2>&1)
    split_rc=$?
    set -e
    stop_stub

    s_connects=$(grep -c "accepted as cid" "$jlog5" || true)
    split_ok=$(w5_split_shape "$jlog5")
    split_collapsed=$(w5_collapsed_ms "$jlog5")
fi

if [ -z "$w5_fail" ]; then
    printf '%s\n' "$split_out" | sed 's/^/  | /'

    # THE CONTAMINATION GUARD IS TWO-SIDED, AND THE DEFICIT ARM IS THE ONE THAT
    # MATTERS HERE. An EXCESS means somebody else's client reached our stub, and
    # the standing rule is that such a run comes out GREEN. A DEFICIT is the
    # mirror image and inverts that rule: our fixture reached somebody else's
    # listener, so its frames are in THEIR log and not in $jlog5 — after which
    # the `split_ok` arm below reports "the precondition never happened", which
    # is a true statement about this log and a completely misleading one about
    # the ROM under test. A red with a plausible wrong reason is worse than a
    # green, because a green invites suspicion and a red invites a diagnosis.
    #
    # FOUR IS EXACT, NOT A MARGIN: start_stub's port probe makes one (it breaks
    # out of its loop on the first success) and split-command.py's connect() has
    # no retry, so its B, A and the fresh client afterwards make three.
    #
    # THE RETRIES DID NOT MOVE THESE BOUNDS, and that was a property of retrying
    # the RUN rather than the fixture: start_stub's redirection truncates the
    # log, so what is counted here is always one attempt's worth. An earlier
    # version re-ran the fixture inside one run and had to scale the upper bound
    # to 1 + 3 x attempts; retrying the emulator removed that complication
    # rather than solving it. (Since issue #49 there is one attempt and no
    # retry at all; the bounds are unchanged.)
    #
    # A STAGING FAILURE IN THE FIXTURE LANDS IN THE DEFICIT ARM, and that is
    # correct: the fixture stops before opening its third connection, prints
    # "STAGING: <reason>" into the `  | ` block above, and nothing was tested.
    #
    # AND A GENUINE ISSUE-#13 RED STILL MAKES FOUR, which is what stops this arm
    # mislabelling the defect W5 exists to catch. The A and B verdicts in
    # split-command.py set `failed` and fall through; the only paths that return
    # before opening the third connection are its own preconditions, which print
    # their own reason into the `  | ` block above and are ambiguous in exactly
    # the way this arm reports.
    #
    # Measured on the shipped fixture, 2026-08-11: 4, with the run green — and
    # again on a real, unstaged W5 failure captured the same night, which is
    # what says four survives the check going red for its own reasons.
    #
    # THE DEFICIT ARM DOES NOT SAY "CONTAMINATED", DELIBERATELY, where the
    # excess arm does. An excess can only be somebody else's client; a deficit
    # has a second cause — the fixture's own precondition paths, which return
    # before opening their third connection — and naming a cause we have not
    # established would be this bench asserting rather than observing. The `  | `
    # block above carries the fixture's own reason when that is what happened.
    if [ "$s_connects" -gt 8 ]; then
        w5_fail="W5 CONTAMINATED: $s_connects connections in $jlog5 where this attempt makes 4, so this verdict means nothing"
    elif [ "$s_connects" -lt 4 ]; then
        w5_fail="W5 only $s_connects connections in $jlog5 where this attempt makes 4, so nothing here was tested"
    elif [ -z "$split_ok" ] && [ -n "$split_collapsed" ]; then
        w5_fail="W5 the race collapsed: the other client's frame was framed first, $split_collapsed ms after the stub last went quiet"
    elif [ -z "$split_ok" ]; then
        w5_fail="W5 the precondition never happened: no 6/15/1 run of +IPD frames from two connections in $jlog5"
    elif [ "$split_rc" -ne 0 ]; then
        w5_fail="W5 a split command was answered on the wrong connection or from the wrong payload (issue #13)"
    fi
fi

# THE FAILING LOG IS KEPT, WHICHEVER ARM FAILED, because $jlog5 is overwritten
# by the next run of this bench and W5 is the one check here with a history of
# failing intermittently — 1 of 3 on 2026-08-07, 2 of 4 on 2026-08-09, 2 of 2 on
# 2026-08-10. Both of those last two were unreadable by the time anyone looked,
# and reconstructing them cost 19 emulator runs and ~85 minutes without
# reproducing the failure, where the log itself would have answered it in a
# minute. This project's own standard is that a red nobody can re-run is a story
# about a scratch tree; the bench was doing that to itself.
#
# OUTSIDE the start_stub branch on purpose: this block used to sit inside it and
# so skipped the "never listened" arm, which made the unqualified claim in this
# file's header — and in CLAUDE.md — one the code did not deliver. Found in
# review, not by the author.
#
# Timestamped rather than a fixed name, so a second failure does not erase the
# first; `make clean` sweeps them with everything else in $OUT.
if [ -n "$w5_fail" ]; then
    fail "$w5_fail"
    w5_kept=$OUT/dzrp-stub-w5-$(date +%Y%m%dT%H%M%S).log
    if cp -- "$jlog5" "$w5_kept" 2>/dev/null; then
        log "  W5 failed: this run's jnext log is kept as $w5_kept"
    else
        log "  W5 failed and its jnext log could NOT be kept from $jlog5"
    fi
else
    pass "W5 a split command (cid $split_ok) got its own connection and payload, and the other client was answered too"
fi

if [ "$W5_ONLY" != 1 ]; then   # runs 6-11; see W5_ONLY

# ===========================================================================
# Run 6 — W6 and W7: an M1 press while the debugger is STOPPED
#
# Issue #26's second defect, and issue #37, which is the same defect two bytes
# along. mf_rom.asm's entry path answered "what was the machine like before
# this NMI?" on EVERY press, before the dispatch had decided anything, and
# wrote the answers where the DEBUGGEE's saved state lives — so a press taken
# while the DEBUGGER was executing overwrote what dbg_enter had saved when the
# breakpoint was taken:
#
#   W6  slot_backup.slot7 got MAIN_BANK, and the next CMD_CONTINUE would have
#       paged the debugger's own bank into the debuggee's slot 7.
#   W7  backup.speed got the debugger's 28 MHz and backup.io_next_reg the
#       debugger's NextREG latch, and the next CMD_CONTINUE would have handed
#       the debuggee back at the wrong clock.
#
# ONE PRESS SERVES BOTH, AND THEY READ THEIR SUBJECTS BY DIFFERENT ROUTES,
# which is why #37 shipped with no check at all while #26 had one from the day
# it was fixed. CMD_GET_REGISTERS reports slot 7 from that byte rather than
# from the MMU, so W6 is answerable in the protocol; it reports neither the
# turbo mode nor the NextREG latch, so W7 reads MAIN_BANK directly through a
# borrowed MMU slot, as conformance.py's C22/C23 do. See
# test/dzrp/nmi-while-stopped.py, which carries the sequence, the addresses'
# provenance and why each step is the one it is.
#
# THE VERDICTS COME FROM THE CLIENT'S RESULT LINES, NOT FROM ITS EXIT CODE.
# Two checks share one run, so one number cannot carry both; the exit code says
# only whether a verdict was reached at all, and a run that stopped on a
# precondition fails BOTH — neither was tested.
#
# THE SENTINEL IS THE VACUITY GUARD FOR ONE EDGE OF THE WINDOW, NOT BOTH. The
# press must land BETWEEN the client's two reads, and jnext schedules it in
# emulated FRAMES while the client counts wall clock — the same mismatch that
# makes an NMI against a running debuggee unschedulable here (MEMORY.md
# 2026-08-05). The bench waits for jnext's own log to report the second press
# and only then releases the client, so the press cannot follow the second
# read. The other edge — the press must not PRECEDE the setup — is a frame
# margin, and it is asserted from the log below rather than assumed, because
# that direction fails GREEN. See SECOND_NMI_FRAMES.
# ===========================================================================

log ""
log "== run 6: an M1 press while the debugger is stopped, with a bank saved"

sentinel6=$OUT/dzrp-stub-w6.sentinel
rm -f "$sentinel6"

if ! start_stub "$jlog6" "$shot6" "$SECOND_NMI_FRAMES"; then
    fail "W6 the stub never listened on 127.0.0.1:$PORT for the stopped-press run"
    fail "W7 the stub never listened on 127.0.0.1:$PORT for the stopped-press run"
else
    set +e
    SENTINEL="$sentinel6" DZRP_PORT="$PORT" DZRP_TIMEOUT="$DZRP_TIMEOUT" \
        BACKUP_SPEED_ADDR="$BACKUP_SPEED_ADDR" \
        BACKUP_IO_NEXT_REG_ADDR="$BACKUP_IO_NEXT_REG_ADDR" \
        python3 "$NMI_STOPPED" >"$OUT/dzrp-stub-w6.client" 2>&1 &
    client6_pid=$!

    # Wait for the second press to be REPORTED, not merely scheduled. A
    # `Delayed NMI button ... pressed` line is written when it is delivered;
    # the announcement lines jnext prints at startup say "will press", so this
    # pattern cannot match them.
    nmi_seen=0
    for _ in $(seq $((RUN_TIMEOUT * 2))); do
        kill -0 "$client6_pid" 2>/dev/null || break
        if [ "$(grep -c 'Delayed NMI button' "$jlog6" 2>/dev/null || echo 0)" -ge 2 ]; then
            nmi_seen=1
            break
        fi
        sleep 0.5
    done
    # Released either way: a client left waiting on a sentinel that never comes
    # would report the harness fault itself, but only after its own timeout.
    printf 'go\n' > "$sentinel6"

    wait "$client6_pid"
    w6_rc=$?
    set -e
    stop_stub
    sed 's/^/  | /' "$OUT/dzrp-stub-w6.client"

    w6_presses=$(grep -c 'Delayed NMI button' "$jlog6" || true)
    w6_connects=$(grep -c "accepted as cid" "$jlog6" || true)

    # THE LEFT EDGE OF THE WINDOW, asserted from the module's own log exactly as
    # W4 and W5 assert theirs. The sentinel guarantees the press happened before
    # the SECOND read; nothing but a frame count guarantees it happened after
    # the FIRST, and that direction fails GREEN. The client sends
    # W6_SETUP_FRAMES commands before it arms, so at least that many inbound
    # frames must precede the second press. Fewer means the press raced the
    # setup and the run judged nothing.
    w6_before=$(python3 - "$jlog6" <<'EOF'
import re, sys
ipd = 0
presses = 0
for line in open(sys.argv[1], errors='replace'):
    # Both jnext log formats; see W4's comment.
    if '+IPD,' in line:
        ipd += len(re.findall(r'\+IPD,\d+,\d+', line))
    elif re.search(r'\+IPD framing \d+ byte', line):
        ipd += 1
    if 'Delayed NMI button' in line:
        presses += 1
        if presses == 2:
            print(ipd)
            break
else:
    print(-1)
EOF
)

    # EVERY PRECONDITION HERE IS SHARED, because both checks share the run and
    # the press — so a failed one is reported against BOTH. Naming only one
    # would leave a reader crediting the other with a green it never earned.
    w6_why=""
    if [ "$w6_connects" -gt 4 ]; then
        w6_why="CONTAMINATED: $w6_connects connections in $jlog6 where this fixture makes 1"
    elif [ "$w6_presses" -ne 2 ]; then
        w6_why="harness: jnext delivered $w6_presses of 2 NMI presses, so no press was judged"
    elif [ "$nmi_seen" -ne 1 ]; then
        w6_why="harness: the second press was never seen in the log while the client waited"
    elif [ "$w6_before" -lt "$W6_SETUP_FRAMES" ]; then
        w6_why="harness: the press raced the setup — $w6_before commands arrived, needed $W6_SETUP_FRAMES"
    elif [ "$w6_rc" -ne 0 ]; then
        w6_why="precondition: the client rendered no verdict, so nothing was judged"
    fi

    # A MISSING RESULT LINE IS A RED, NEVER A PASS. `grep -c` and not `-q` for
    # the reason the port pre-flight uses it: -q exits at its match, and the
    # SIGPIPE that gives the writer comes back as 141 under pipefail.
    w6_lines=$(grep -c '^RESULT slot7 ' "$OUT/dzrp-stub-w6.client" || true)
    w6_ok=$(grep -c '^RESULT slot7 OK ' "$OUT/dzrp-stub-w6.client" || true)
    w7_lines=$(grep -c '^RESULT saved ' "$OUT/dzrp-stub-w6.client" || true)
    w7_ok=$(grep -c '^RESULT saved OK ' "$OUT/dzrp-stub-w6.client" || true)

    if [ -n "$w6_why" ]; then
        fail "W6 $w6_why"
        fail "W7 $w6_why"
    else
        if [ "$w6_lines" -eq 0 ]; then
            fail "W6 the client printed no slot 7 verdict, so nothing was judged"
        elif [ "$w6_ok" -eq 0 ]; then
            fail "W6 an M1 press while stopped destroyed the debuggee's saved slot 7 bank (issue #26)"
        else
            pass "W6 an M1 press while the debugger is stopped leaves the debuggee's slot 7 bank intact"
        fi

        if [ "$w7_lines" -eq 0 ]; then
            fail "W7 the client printed no saved-state verdict, so nothing was judged"
        elif [ "$w7_ok" -eq 0 ]; then
            fail "W7 an M1 press while stopped destroyed the debuggee's saved clock speed or NextREG select (issue #37)"
        else
            pass "W7 an M1 press while the debugger is stopped leaves the debuggee's saved clock speed intact"
        fi
    fi
fi

# ===========================================================================
# Runs 7 and 8 — W8: a FREELY RUNNING debuggee is stopped from the PC
#
# MILESTONE M2'S ACCEPTANCE CRITERION. Everything this suite has ever shown
# about a resume comes back through a temporary breakpoint the client planted in
# advance (C10, C11): the debuggee stops because it ran into something the
# DEBUGGER put there. Here nothing was planted — the fixture spins in `jr $` —
# and the only thing that can stop it is an asynchronous break. Before M2 the
# answer was a finger on the M1 button, which is dezogif's headline limitation.
#
# THIS FIXTURE INSTALLS THE COPPER LIST ITSELF, AS A COPPER-USING PROGRAM DOES —
# AND THAT IS NOT THE ONLY WAY ONE GETS THERE, WHICH THIS COMMENT DENIED UNTIL
# 2026-08-15. Since then the debugger installs a list on a FIRST cmd_init, so an
# ordinary program needs no source change; W8 therefore CANNOT see that feature,
# because its own fixture arms the Copper and it is green either way. Run 10's
# three-byte fixture is what sees it. The Copper's instruction list is
# write-only, so nothing can merge into a list it cannot read — which is why a
# Copper-using program still carries the two instructions, its own list
# overwriting the debugger's. See test/dzrp/pause-running.py and
# doc/ASYNCHRONOUS-BREAK-DESIGN.md §0.1.
#
# RUN 8 IS THE CONTROL AND IT IS NOT OPTIONAL, for W3's reason exactly: without
# it, a notification arriving after a CMD_PAUSE is not evidence that the PAUSE
# caused it. The same client runs with the pause withheld and NOTHING may come
# back — which also excludes "the debuggee stopped by itself" and "the debuggee
# never ran". Re-runnable rather than a story about a scratch tree:
# PAUSE_RUNNING_CONTROL=0 turns it off, and W8's own run is unchanged.
# ===========================================================================

PAUSE_RUNNING_CONTROL=${PAUSE_RUNNING_CONTROL:-1}

# W9 reads this, and the script runs under `set -u`: a W8 whose stub never
# listened would otherwise leave it unset and abort the run rather than
# reporting. 0 is the honest default — nothing has been shown green yet.
w8_ok=0

log ""
log "== run 7: a freely running debuggee, stopped from the PC (M2)"

if ! start_stub "$jlog8" "$shot8"; then
    fail "W8 the stub never listened on 127.0.0.1:$PORT for the pause run"
else
    set +e
    w8_out=$(DZRP_PORT="$PORT" DZRP_TIMEOUT="$DZRP_TIMEOUT" python3 "$PAUSE_RUNNING" 2>&1)
    w8_rc=$?
    set -e
    stop_stub
    printf '%s\n' "$w8_out" | sed 's/^/  | /'

    w8_connects=$(grep -c "accepted as cid" "$jlog8" || true)
    w8_ok=$(printf '%s' "$w8_out" | grep -c '^RESULT pause OK ' || true)
    w8_lines=$(printf '%s' "$w8_out" | grep -c '^RESULT pause ' || true)

    # The control's own run, and its verdict is folded into W8's: a green
    # subject with a red control means nothing was demonstrated.
    w8c_ok=1
    w8c_why=""
    if [ "$PAUSE_RUNNING_CONTROL" -ne 0 ]; then
        log ""
        log "== run 8: the same, with the CMD_PAUSE withheld (control)"
        if ! start_stub "$jlog8c" "$shot8c"; then
            w8c_ok=0
            w8c_why="the stub never listened for the control run"
        else
            set +e
            w8c_out=$(W8_NO_PAUSE=1 DZRP_PORT="$PORT" DZRP_TIMEOUT="$CONTROL_TIMEOUT" \
                python3 "$PAUSE_RUNNING" 2>&1)
            set -e
            stop_stub
            printf '%s\n' "$w8c_out" | sed 's/^/  | /'
            if [ "$(printf '%s' "$w8c_out" | grep -c '^RESULT pause OK control')" -eq 0 ]; then
                w8c_ok=0
                w8c_why="something came back with no CMD_PAUSE sent, so W8's break is not the pause"
            fi
        fi
    fi

    # The count is TWO — start_stub's port probe plus pause-running.py's single
    # open_remote — and was measured, not derived, when W9 was reviewed. It read
    # "1" here until then, harmlessly, because this arm has only an upper bound.
    # It is corrected because W9 below now has a LOWER one, and a stale figure in
    # the comment beside it is a trap for whoever gives this check the same
    # two-sided treatment.
    if [ "$w8_connects" -gt 4 ]; then
        fail "W8 CONTAMINATED: $w8_connects connections in $jlog8 where this fixture makes 2"
    elif [ "$w8_rc" -ne 0 ] || [ "$w8_lines" -eq 0 ]; then
        fail "W8 precondition: the client rendered no verdict, so nothing was judged"
    elif [ "$w8c_ok" -eq 0 ]; then
        fail "W8 control: $w8c_why"
    elif [ "$w8_ok" -eq 0 ]; then
        fail "W8 $(printf '%s' "$w8_out" | sed -n 's/^RESULT pause BAD //p' | head -1)"
    else
        pass "W8 CMD_PAUSE stops a freely running debuggee and the stub serves on"
    fi

    # W11 AND W12 RIDE ON W8'S PAUSE, as W7 rides on W6's press: one break, three
    # subjects, each with its own RESULT line so a red names which. A missing
    # line is a red, never a pass. They are not gated on W8: the client prints
    # them before W8's own verdict, and a red W8 with a green W11 is still a
    # statement about the order the stub used.
    w11_lines=$(printf '%s' "$w8_out" | grep -c '^RESULT order ' || true)
    w11_ok=$(printf '%s' "$w8_out" | grep -c '^RESULT order OK ' || true)
    if [ "$w11_lines" -eq 0 ]; then
        fail "W11 precondition: no notification was seen, so the order was never judged"
    elif [ "$w11_ok" -eq 0 ]; then
        fail "W11 $(printf '%s' "$w8_out" | sed -n 's/^RESULT order BAD //p' | head -1)"
    else
        pass "W11 a poll break answers CMD_PAUSE before it sends NTF_PAUSE"
    fi

    w12_lines=$(printf '%s' "$w8_out" | grep -c '^RESULT tmpbp ' || true)
    w12_ok=$(printf '%s' "$w8_out" | grep -c '^RESULT tmpbp OK ' || true)
    if [ "$w12_lines" -eq 0 ]; then
        fail "W12 precondition: the client never reached the read, so nothing was judged"
    elif [ "$w12_ok" -eq 0 ]; then
        fail "W12 $(printf '%s' "$w8_out" | sed -n 's/^RESULT tmpbp BAD //p' | head -1)"
    else
        pass "W12 a manual break takes the step's unreached temporary breakpoint out"
    fi
fi

# ===========================================================================
# Run 9 — W9: the same, with the debuggee using the OTHER UART (issue #42)
#
# W8 AND W9 ARE ONE RUN DIFFERING IN ONE FLAG, which is what makes a red here
# attributable to the UART select and to nothing else. The fixture's last act
# before it spins is `ld bc,0x153B / ld a,0x40 / out (c),a` — a debuggee taking
# the Raspberry Pi header's UART, which THIS BUILD DOES NOT OWN and is not
# using. Nothing is contended; the two channels are independent.
#
# WHAT IT COSTS WITHOUT THE FIX IS THE WHOLE FEATURE. 0x153B is a shared
# pointer: every access to 0x133B, 0x143B and 0x163B refers to whichever channel
# it selects (ports.txt:370). So the poll's `in a,(0x133B)` reads the Pi UART's
# status, which is empty for ever, and CMD_PAUSE never breaks in — silently, and
# with the stub otherwise perfectly healthy. Measured red against main's ROM
# before the guard existed.
#
# NO SEPARATE CONTROL RUN, and that is deliberate rather than a saving: W8 IS
# the control. Same client, same fixture, same emulator, with the select left
# alone — so a green W8 beside a red W9 isolates the select, and a red W8 says
# the pair proves nothing whatever W9 reports. Which is why W9's verdict names
# W8 when W8 has already failed.
#
# IT RUNS THE SHIPPED ROM, AND IT DID NOT ALWAYS. jnext reported the UART select
# in BIT 3 of a 0x153B read where the hardware reports it in bit 6
# (serial/uart.vhd:355 and :371; ports.txt:370 in words), while honouring bit 6
# on WRITES — so the shipped guard, which masks 0x40 because that is what a real
# Next returns, never saw the debuggee's change here and this check could not go
# green against a shipped ROM however correct that ROM was. Measured: it did not.
# Run 9 therefore installed a ROM built SELECT_MASK=0x48, one assembler constant
# apart, which accepted either bit.
#
# jnext#253 (0.99.155) moved the read-back to bit 6, so the seam is deleted and
# this run uses "$ROM". THAT IS STRICTLY MORE THAN THE PROBE BOUGHT: the probe
# exercised the compare, the borrow branch, both writes with bit 4 clear, the
# status read between them and the flags surviving the restore, but explicitly
# NOT whether 0x40 is the right bit — which was the one thing left resting on the
# VHDL alone. The shipped mask is now what runs, so a ROM masking the wrong bit
# fails here rather than passing.
#
# WHAT IS STILL NOT COVERED is the bit position on SILICON. jnext agrees with the
# VHDL now, which is two readings of one source rather than two sources; only a
# real Next settles it.
# ===========================================================================

log ""
log "== run 9: the debuggee takes the other UART's select, then is paused (#42)"

if ! start_stub "$jlog9" "$shot9"; then
    fail "W9 the stub never listened on 127.0.0.1:$PORT for the stolen-select run"
else
    set +e
    w9_out=$(W9_STEAL_SELECT=1 DZRP_PORT="$PORT" DZRP_TIMEOUT="$DZRP_TIMEOUT" \
        python3 "$PAUSE_RUNNING" 2>&1)
    w9_rc=$?
    set -e
    stop_stub
    printf '%s\n' "$w9_out" | sed 's/^/  | /'

    w9_connects=$(grep -c "accepted as cid" "$jlog9" || true)
    w9_ok=$(printf '%s' "$w9_out" | grep -c '^RESULT pause OK ' || true)
    w9_lines=$(printf '%s' "$w9_out" | grep -c '^RESULT pause ' || true)

    # THE GUARD IS TWO-SIDED, AND THE LOWER HALF IS THE ONE THAT INVERTS THE
    # STANDING RULE. An EXCESS means somebody else's client reached our stub,
    # which is the documented hazard and comes out GREEN. A DEFICIT means the
    # opposite — our own fixture reached somebody else's listener, so its frames
    # are in that run's log and not in ours — and without this arm the run falls
    # through to "the client rendered no verdict", which is RED WITH A PLAUSIBLE
    # WRONG REASON, and a reader would go looking for a defect in the stub.
    # Exactly the disease ERRORS.md records for W5, which was given its lower
    # bound one day before this check was written; the lesson did not travel,
    # and the reviewer of issue #42 is what caught that.
    #
    # TWO IS EXACT, NOT A MARGIN: start_stub's port probe makes one (its loop
    # breaks on first success) and pause-running.py opens exactly one remote
    # (its single open_remote), with no retry anywhere. A genuine W9 red still
    # makes two, because the verdict block runs after both.
    #
    # DERIVED FROM THE FIXTURES RATHER THAN MEASURED AGAINST A RUN — the bench
    # could not be run when this arm was written. If it is wrong it fails loudly
    # on the first full run rather than passing something through, which is the
    # right direction for a guard, but confirm the figure then.
    if [ "$w9_connects" -gt 4 ]; then
        fail "W9 CONTAMINATED: $w9_connects connections in $jlog9 where this fixture makes 2"
    elif [ "$w9_connects" -lt 2 ]; then
        fail "W9 only $w9_connects connections in $jlog9 where this fixture makes 2, so nothing here was tested"
    elif [ "$w8_ok" -eq 0 ]; then
        fail "W9 W8 is red, so this pair isolates nothing: fix W8 first"
    elif [ "$w9_rc" -ne 0 ] || [ "$w9_lines" -eq 0 ]; then
        fail "W9 precondition: the client rendered no verdict, so nothing was judged"
    elif [ "$w9_ok" -eq 0 ]; then
        fail "W9 the debuggee's UART select blinded the pause: $(printf '%s' "$w9_out" | sed -n 's/^RESULT pause BAD //p' | head -1)"
    else
        pass "W9 CMD_PAUSE still breaks in with the debuggee holding the other UART's select"
    fi
fi

# ===========================================================================
# Run 10 - W10: THE DEBUGGER'S OWN COPPER LIST IS WHAT DRIVES THE BREAK
#
# W8's fixture installs the Copper list itself, so it is green whether or not
# the debugger installs one and cannot see this feature at all. W10's fixture is
# THREE BYTES - `di : jr $` - and installs nothing: no NR 0x06 gate, no list. So
# the only thing that can raise a Multiface NMI 50 times a second is the list
# cmd_init armed, and a break here is that list and nothing else.
#
# IT NEEDS ITS OWN EMULATOR RUN, and that is not tidiness. The Copper outlives
# the program that wrote it - which is the whole premise of the feature - so a
# W10 sharing a machine with W8 would break in off W8's fixture's list and pass
# for the wrong reason.
#
# Shown red the decisive way, one ROM apart with this same fixture and client:
# against main's ROM the client reports "no response to CMD_PAUSE within 25s".
# ===========================================================================
log ""
log "== run 10: a debuggee that installs no Copper list, stopped from the PC"

if ! start_stub "$jlog10" "$shot10"; then
    fail "W10 the stub never listened on 127.0.0.1:$PORT for the no-Copper run"
else
    set +e
    w10_out=$(W10_NO_COPPER=1 DZRP_PORT="$PORT" DZRP_TIMEOUT="$DZRP_TIMEOUT" \
        python3 "$PAUSE_RUNNING" 2>&1)
    w10_rc=$?
    set -e
    stop_stub
    printf '%s\n' "$w10_out" | sed 's/^/  | /'

    w10_connects=$(grep -c "accepted as cid" "$jlog10" || true)
    w10_ok=$(printf '%s' "$w10_out" | grep -c '^RESULT pause OK ' || true)
    w10_lines=$(printf '%s' "$w10_out" | grep -c '^RESULT pause ' || true)
    # ASSERTED rather than taken by construction: if W10_NO_COPPER ever stopped
    # being honoured this would silently become a second W8 - green, and testing
    # nothing. Two-sided on connections for W9's reason.
    w10_bare=$(printf '%s' "$w10_out" | grep -c '^FIXTURE 3 bytes, copper=no$' || true)

    if [ "$w10_connects" -gt 4 ]; then
        fail "W10 CONTAMINATED: $w10_connects connections in $jlog10 where this fixture makes 2"
    elif [ "$w10_connects" -lt 2 ]; then
        fail "W10 only $w10_connects connections in $jlog10 where this fixture makes 2, so nothing was tested"
    elif [ "$w10_bare" -eq 0 ]; then
        fail "W10 precondition: the fixture was not the bare 3-byte one, so it may have armed the Copper itself"
    elif [ "$w10_rc" -ne 0 ] || [ "$w10_lines" -eq 0 ]; then
        fail "W10 precondition: the client rendered no verdict, so nothing was judged"
    elif [ "$w10_ok" -eq 0 ]; then
        fail "W10 the debugger's own Copper list did not break in: $(printf '%s' "$w10_out" | sed -n 's/^RESULT pause BAD //p' | head -1)"
    else
        pass "W10 a debuggee that installs no Copper list is still stopped by CMD_PAUSE"
    fi
fi

# ===========================================================================
# Run 11 - W13: A RE-ATTACH'S CMD_INIT AS THE POLL'S WAKING COMMAND (#48)
#
# Since #48 a poll break runs the command that woke it BEFORE it notifies. If
# that command is CMD_INIT - a client re-attaching to a running debuggee - it
# leaves PRGM_LOADING, and an NTF_PAUSE that writes PRGM_STOPPED after it makes
# the next CMD_CONTINUE skip its "loading finished" branch. The verdict is
# prgm_state itself, read out of MAIN_BANK by the slot-5 borrow W7 uses, at the
# address the build's label table gives. Its own run so the debuggee it wakes
# is a fresh, freely running one.
# ===========================================================================
log ""
log "== run 11: a running debuggee woken by a re-attaching client's CMD_INIT"

if ! start_stub "$jlog11" "$shot11"; then
    fail "W13 the stub never listened on 127.0.0.1:$PORT for the re-attach run"
else
    set +e
    w13_out=$(W13_WAKE_INIT=1 PRGM_STATE_ADDR="$PRGM_STATE_ADDR" DZRP_PORT="$PORT" \
        W14_WAKE_LOOPBACK=1 STACK_TOP_ADDR="$STACK_TOP_ADDR" \
        DZRP_TIMEOUT="$DZRP_TIMEOUT" python3 "$PAUSE_RUNNING" 2>&1)
    w13_rc=$?
    set -e
    stop_stub
    printf '%s\n' "$w13_out" | sed 's/^/  | /'

    w13_connects=$(grep -c "accepted as cid" "$jlog11" || true)
    w13_ok=$(printf '%s' "$w13_out" | grep -c '^RESULT initstate OK ' || true)
    w13_lines=$(printf '%s' "$w13_out" | grep -c '^RESULT initstate ' || true)

    if [ "$w13_connects" -gt 4 ]; then
        fail "W13 CONTAMINATED: $w13_connects connections in $jlog11 where this fixture makes 2"
    elif [ "$w13_connects" -lt 2 ]; then
        fail "W13 only $w13_connects connections in $jlog11 where this fixture makes 2, so nothing was tested"
    elif [ "$w13_rc" -ne 0 ] || [ "$w13_lines" -eq 0 ]; then
        fail "W13 precondition: the client rendered no verdict, so nothing was judged"
    elif [ "$w13_ok" -eq 0 ]; then
        fail "W13 $(printf '%s' "$w13_out" | sed -n 's/^RESULT initstate BAD //p' | head -1)"
    else
        pass "W13 a re-attach's CMD_INIT woke the debuggee and left prgm_state LOADING"
    fi

    # W14 rides on the same client and the same connections, so W13's
    # contamination arms above cover it. A W13 precondition stops the client
    # before W14 is staged, and is reported as W14's precondition too.
    w14_ok=$(printf '%s' "$w13_out" | grep -c '^RESULT loopsp OK ' || true)
    w14_lines=$(printf '%s' "$w13_out" | grep -c '^RESULT loopsp ' || true)
    if [ "$w13_connects" -gt 4 ] || [ "$w13_connects" -lt 2 ]; then
        fail "W14 not judged: W13's run did not make the connections it should, see W13"
    elif [ "$w13_rc" -ne 0 ] || [ "$w14_lines" -eq 0 ]; then
        fail "W14 precondition: the client rendered no verdict, so nothing was judged"
    elif [ "$w14_ok" -eq 0 ]; then
        fail "W14 $(printf '%s' "$w13_out" | sed -n 's/^RESULT loopsp BAD //p' | head -1)"
    else
        pass "W14 a loopback-woken poll break wrote nothing above debug_stack.top"
    fi
fi


fi   # runs 6-11

# ===========================================================================
# Summary
# ===========================================================================

log ""
if [ "$failures" -ne 0 ]; then
    log "Diagnosis:"
    if [ "$W5_ONLY" = 1 ]; then
        log "  jnext log:    $jlog5"
        log "  screenshot:   $shot5"
        exit 1
    fi
    log "  jnext logs:   $jlog  $jlog2  $jlog3  $jlog4  $jlog5  $jlog6  $jlog8  $jlog8c  $jlog9  $jlog10  $jlog11"
    log "  screenshots:  $shot  $shot2  $shot3  $shot4  $shot5  $shot6  $shot8  $shot8c  $shot9  $shot10  $shot11"
fi

exit "$((failures > 0 ? 1 : 0))"
