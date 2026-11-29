#!/usr/bin/env python3
"""The hardware bench: the checks that can only be answered by a real Next.

    make test-hardware NEXT_IP=192.168.1.42

WHY THIS EXISTS, AND WHY IT IS NOT JUST `make test-dzrp REMOTE=...`.

When this was written nothing in the project had ever run on a ZX Spectrum Next
— that changed on 2026-08-04, and the whole conformance suite has since passed
on one (see doc/HARDWARE-TESTING.md). The reason this script exists is
unchanged: every layer of the test pyramid — screenshots, files on an SD image,
bytes over a socket, and the DZRP conformance suite itself — CAN run inside
jnext, and jnext is an emulator of the machine rather than the machine. Two of
its fictions are known and written down: it models **baud as timing only**, so
the stub's 115200 would have passed at any rate, and its ESP module is
**permanently associated**, because jnext implements no `AT+CWJAP=` at all. A
third was suspected when this was written and is now established: jnext numbers
inbound connection ids from 1, having reserved slot 0 for outbound, and real
firmware gives the first inbound connection id **0**. Verified indirectly on
2026-08-04, by the failure it caused — the stub used `esp_conn_id == 0` as its
"no client" marker and discarded every reply on a real Next.

`make test-dzrp REMOTE=tcp:<ip>:11000` already speaks DZRP to anything, real
hardware included, and it is the right tool for "are the command handlers
correct". It is **not** the right tool for "is the emulator lying to us",
because it asks the same questions of hardware that it asks of jnext, and gets
the same answers when everything is fine. This script asks the questions whose
answers are only interesting on silicon:

  H1  Something is listening on the Next at all — and it then opens and closes a
      DZRP session, so the bench does not begin by making a healthy Next report
      an error. See h1_listener.
  H2  DZRP conformance — DELEGATED to conformance.py, not reimplemented.
  H3  The inbound connection id is read rather than assumed, on real firmware.
  H4  Round-trip latency, MEASURED. The plan called 10-100 ms an "estimate".
  H5  Throughput, MEASURED. The plan called "tens of KB/s" an "estimate".
  H7  Asynchronous break — a freely running debuggee stopped by CMD_PAUSE, with
      its control. DELEGATED to pause-running.py, which is bench check W8.
      Milestone M2's acceptance criterion, and the half of it no emulator can
      settle. It first ran on hardware 2026-08-11 and passed, with its control.
  H7a The same pause answers CMD_PAUSE before it sends NTF_PAUSE (#48; W11).
  H7b The same pause takes the step's unreached temporary breakpoint out (#45;
      W12). Both ride on H7's one pause and have no run of their own.

H4 and H5 moved two rows of the plan's Appendix A off the "estimate" rung of its
evidence ladder on 2026-08-05, with these checks' own numbers, and they keep
re-measuring because a figure from one evening is not a property of the link.
Their *numbers* are reported as MEASURED rather than PASS, because a figure is
not a verdict and a check that cannot fail must not be allowed to look like one
that can.

That is a statement about the numbers, NOT about the whole of H5. H5 also
carries a real FAIL: a large payload that comes back corrupted is the
reassembly path meeting framing we did not write, which is a genuine finding
and does flip the exit code. An earlier version of this paragraph said H4 and
H5 "never affect the exit code", which was simply false of the code beneath it.

WHAT H3 CANNOT DO, stated here because the first draft of the accompanying
document claimed otherwise twice. H3 shows that the connection id is READ from
the `+IPD` header rather than assumed. It does NOT observe what the module's
ids actually ARE, and no PC-side check can: the headers are consumed by the
stub, and what reaches this script is DZRP frames with the id already stripped.
So the ids are NOT observable from here, by this bench or any successor to it
that talks only over the socket. What real firmware numbers them from is
nevertheless known — the first inbound connection is id 0 — and it was learnt
the expensive way rather than by a check: see the paragraph at the top.

H1 IS LOAD-BEARING FAR BEYOND ITS ONE LINE OF CODE. A TCP connection that
completes proves, in a single observation and on real hardware: that tbblue
loaded our `enNextMf.rom` (open question 2 — whether the firmware checksums it
— is answered "no" the moment this works); that the M1 button NMI was taken and
`nmi66h` accepted the cause; that `MAIN` was relocated into a RAM bank at slot
7 and is executing; that the core-version check passed; that UART0 came up at a
rate the real ESP-01 actually answers at; and that the module accepted `ATE0`,
`AT+CIPMUX=1` and `AT+CIPSERVER=1,11000`. When this was written every one of
those was inherited from a jnext run and none had been seen on hardware; all of
them have now, many times. What H1 still buys is that it establishes the whole
chain in ONE observation, so a failure below it has a known-good foundation.

SO IF H1 FAILS, EVERYTHING BELOW IT IS SKIPPED AND SAYS SO. It is not reported
as five failures. ERRORS.md carries an entry for exactly this mistake — a
frame-bounded emulator run died under a client and produced three "findings"
that were all one harness artefact — and its lesson is that a test which can
fail for a reason outside its own subject has to say so.

WHAT THIS SCRIPT CANNOT SEE, and none of it is hidden:

  * MOST of the Next's screen. Whether the stub drew its UI at all, and what
    the core version reads, are observations for the human at the machine, and
    doc/HARDWARE-TESTING.md carries them as a checklist. **The error area is
    NOT** — H6 reads it over DZRP and reports the text, which is why a run
    prints "the error area is CLEAN" rather than asking you to look. This
    bullet said the whole screen was unreachable until 2026-08-08; it was true
    when written and H6, added to this same file on 2026-08-06, made it false.
  * THE RESUME PATH IS COVERED, and an earlier version of this comment said it
    was not. This script sends no CMD_CONTINUE of its own — a bare one against
    an unloaded machine is a crash, not a test — but H2 DELEGATES to
    conformance.py, and that suite carries C10/C11, which load a fixture, plant
    a temporary breakpoint and resume into it. So a passing H2 means the resume
    path ran wherever this was pointed, hardware included. The claim that no
    CMD_CONTINUE had reached a Next was written from what this file does and
    not from what it runs. Kept here as the correction, since the run that
    disproved it printed the false version underneath its own evidence.

    What that leaves genuinely untested is below.
  * (The stackless-NMI return ADDRESS used to be listed here. It was closed on
    2026-08-05 by a human pressing the M1 button during a real DeZog session,
    which is still something neither this script nor jnext can do.)
  * (AltROM on hardware used to be listed here too, and that became untrue by
    the same delegation. C10's temporary breakpoint is an RST 0; while the
    debuggee runs slot 0 holds ROM_BANK with the AltROM enabled and nothing
    disables it, so that RST 0 can only reach the debugger through the code
    copy_altrom installs at 0x0000. C10 has passed on a Next, so the patched
    AltROM executed there.)
  * The UART build. It needs a joy-port cable and a USB serial adapter; the
    conformance suite reaches it as serial:<dev>:<baud> when someone has that
    hardware set up, and this script does not pretend to.

The full list of what a green run does NOT establish is doc/HARDWARE-TESTING.md,
which is where the UNCOVERED block this script used to print after every summary
now lives.
"""

import argparse
import os
import re
import statistics
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dzrp"))

import dzrp  # noqa: E402
import screen  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CONFORMANCE = os.path.join(HERE, "dzrp", "conformance.py")
PAUSE_RUNNING = os.path.join(HERE, "dzrp", "pause-running.py")
# Seconds between the control's hang-up and the check's connect. See
# h7_async_break: the stub needs ~0.2 s to deal with the hang-up, and a check
# connecting inside that window is either mistaken for a re-attach or loses its
# CMD_INIT to the drain. A margin, not a measurement of anything.
CONTROL_SETTLE = 1.0

PASS, FAIL, SKIP, MEASURED = "PASS", "FAIL", "SKIP", "MEAS"

# Colour, on the same terms as conformance.py and the Makefile's help target:
# a terminal, and NO_COLOR unset. MEAS is deliberately NOT green — it is a
# number, not a verdict, and colouring it like a pass would undo the
# distinction the MEASURED status exists to draw.
_ANSI = re.compile(r"\033\[[0-9;]*m")
_CODES = {PASS: "\033[1;32m", FAIL: "\033[1;31m", SKIP: "\033[1;33m",
          MEASURED: "\033[1;36m"}
COLOUR = bool(sys.stdout.isatty()) and not os.environ.get("NO_COLOR")


def strip_ansi(text):
    """Colour codes must never reach a parser. See classify()."""
    return _ANSI.sub("", text)


def paint(status):
    if not COLOUR:
        return "%-5s" % status
    return "%s%-5s\033[0m" % (_CODES.get(status, ""), status)


def connect(host, port, timeout, socket_attempts=20, protocol_attempts=2, budget=None):
    """Open a DZRP conversation, retrying briefly, and send CMD_INIT.

    Returns (conversation, retries). THE RETRY COUNT IS PART OF THE RESULT, not
    an internal detail: a transport that needed three goes to answer is not the
    same machine as one that answered first time, and this bench exists to
    report what hardware actually does rather than to flatter it. Callers put
    the number in their own detail line, so a retry-smoothed PASS cannot read
    as a clean one. The same logic as H4/H5 being MEASURED rather than PASS.

    THE TWO BUDGETS ARE SEPARATE BECAUSE THE TWO FAILURES COST DIFFERENT
    AMOUNTS. A refused TCP connect fails in microseconds, so twenty of them are
    free and worth having. A protocol stall costs the FULL timeout — 15 seconds
    by default — so twenty of those is five minutes. The first version of this
    function reused one budget for both, and the measured result was a
    persistent fault taking 6m25s to report where it had previously taken 15s:
    a 25x regression in exactly the dimension that matters when somebody is
    sitting in front of a real Next waiting to be told what is wrong. Two
    protocol attempts ride out a single jitter spike, which is the transient
    this is for.

    THE PER-CALL BOUND IS NOT THE BENCH'S TIME-TO-REPORT, and an earlier
    version of this paragraph conflated them. One `connect()` costs at most two
    protocol attempts — about thirty seconds at the default timeout — but the
    bench makes several. Measured against a build with the connection id
    deliberately hardcoded: the whole run takes about **two minutes**, against
    6m25s before the budgets were split.

    The extra time in that particular run was H4's and H5's own fresh
    connections each needing a retry cycle, because the hardcoded id happened
    to coincide with jnext's low-id reuse timing — a property of how that
    specific break interacts with the emulator, not a general rule that one
    fault stalls every connection. The first draft of this paragraph gave the
    general version, which was a plausible mechanism rather than the traced
    one, and ERRORS.md already carries an entry about the difference.

    Thirty seconds was this author's arithmetic; two minutes is what a
    stopwatch said.

    `budget` is a wall-clock backstop over the whole thing, so no combination
    of slow failures can run away regardless of the counts.

    Two details here are copied from conformance.py rather than invented, so
    that the two benches agree about what talking to a remote involves:

      * THE RETRY. A remote that serves one client at a time needs a moment to
        start listening again after the previous connection closed. Calling
        that transient gap an unreachable remote is a false failure, and on a
        WiFi link the gap is longer than on localhost.
      * THE CMD_INIT. Every check in the conformance suite opens with one on
        its fresh connection. Whether our stub strictly requires it is not the
        point — a hardware bench that establishes the session differently from
        the suite it delegates to would be measuring a different thing.

    The preamble is pinned to absent (start_byte=None) rather than autodetected
    because this bench only ever talks to the WiFi build, where the 0xA5
    preamble must NOT be present. Autodetecting would quietly accept a ROM that
    emits it — which would mean the UART build was installed by mistake, the
    single likeliest setup error, and exactly the thing H1 cannot distinguish.

    THE RETRY COVERS THE CMD_INIT AS WELL AS THE CONNECT, and the first version
    of this function did not: the init was one line below the `except`, so a
    protocol-level stall aborted immediately with every remaining attempt
    unused, while this docstring claimed the retry protected against exactly
    that. It matters most on the target this bench is for. The stub's own RX
    budget is about 100 ms (`ESP_RX_WAIT` in transport_esp.asm), against a
    WiFi round trip the plan budgeted at 10-100 ms and this check has since
    measured at 10.8-23.6 ms (Appendix A, verified 2026-08-05) — so a jitter
    spike past that budget makes the *stub* reset through `rx_timeout` and
    drop the exchange, which is a transient this must ride out rather than
    report as a dead machine. Found in review, by measurement rather than by
    reading.
    """
    if budget is None:
        budget = max(40.0, timeout * 3.0)
    deadline = time.monotonic() + budget
    socket_left, protocol_left = socket_attempts, protocol_attempts
    retries, last = 0, None

    while True:
        d = None
        try:
            d = dzrp.Dzrp(dzrp.TcpTransport(host, port, timeout),
                          start_byte=None, base_timeout=timeout)
            d.command(dzrp.CMD_INIT, dzrp.init_payload())
            return d, retries
        except OSError as e:
            last, socket_left = e, socket_left - 1
            remaining = socket_left
        except dzrp.DzrpError as e:
            last, protocol_left = e, protocol_left - 1
            remaining = protocol_left

        # Close before retrying. The module serves four inbound connections at
        # most, so leaking one per attempt would exhaust them long before the
        # attempts ran out, and turn a transient into a wedge.
        if d is not None:
            try:
                d.close()
            except Exception:
                pass

        retries += 1
        if remaining <= 0:
            raise OSError("gave up on %s:%d after %d attempts — %s" % (
                host, port, retries, last))
        if time.monotonic() >= deadline:
            raise OSError("gave up on %s:%d after %d attempts and %.0fs — %s" % (
                host, port, retries, budget, last))
        time.sleep(0.25)


def retry_note(retries):
    """The clause a check appends when getting connected was not clean.

    Empty when it was, so a clean run reads exactly as before. Non-empty is
    deliberately conspicuous: an intermittent transport that eventually answers
    is a finding about the hardware, and it is the finding this bench would
    otherwise be least able to see, because everything downstream succeeds.
    """
    if not retries:
        return ""
    return "  [NOT CLEAN: %d connect retr%s needed]" % (
        retries, "y" if retries == 1 else "ies")


class Results:
    """Check outcomes, in order, with the counts the summary is derived from.

    Derived rather than written down: the headless bench once hardcoded "5/5"
    in its summary line and kept saying so after a sixth check was added, which
    is a small lie in exactly the place a reader trusts.
    """

    def __init__(self):
        self.rows = []

    def add(self, tag, status, detail):
        self.rows.append((tag, status, detail))
        print("  %-4s %s %s" % (tag, paint(status), detail), flush=True)

    def count(self, status):
        return sum(1 for _, s, _ in self.rows if s == status)

    def failed(self):
        return self.count(FAIL) > 0


# --------------------------------------------------------------------------
# H1 — is anything there
# --------------------------------------------------------------------------


def h1_listener(host, port, timeout, results):
    """A completed TCP handshake, and what it proves is in the module docstring.

    IT THEN OPENS AND CLOSES A DZRP SESSION ON THE SAME CONNECTION, and that is
    a fix rather than a flourish. H1 used to connect and drop the socket, which
    is a TCP event and not a DZRP one: the module emits `<id>,CLOSED`, the stub
    is idle, and that line ends `cmd_loop`'s wait and then fails to parse as a
    `+IPD` header — reaching `drain_main`, which paints `Last Error: RX Timeout`
    on a machine with nothing wrong with it (MEMORY.md 2026-08-06, issue #16).
    So the first thing a bench run did to a healthy Next was make it report a
    fault, which is confusing at exactly the moment a reader is deciding whether
    the machine is well.

    THE SAME CONNECTION IS THE WHOLE POINT. Opening a second one to close
    tidily would leave the first one's bare drop — and the error — in place.

    THE TIMING STILL MEASURES THE CONNECT ALONE, taken before any DZRP traffic,
    so the number this row reports means what it always did and stays comparable
    with earlier runs.

    A FAILED SESSION DOES NOT FAIL H1, deliberately. H1's subject is "is
    anything listening", and it gates everything below it — a FAIL here skips
    the rest of the bench. A stub that accepts TCP but will not speak DZRP is a
    real finding and it belongs to H2, which tests exactly that with fifteen
    checks and a proper vocabulary for what went wrong. Failing H1 instead would
    skip H2 and report the one thing as the other.
    """
    started = time.monotonic()
    try:
        transport = dzrp.TcpTransport(host, port, timeout)
    except OSError as e:
        results.add("H1", FAIL, "no listener on %s:%d after %.1fs — %s" % (
            host, port, time.monotonic() - started, e))
        return False
    elapsed_ms = (time.monotonic() - started) * 1000

    d = dzrp.Dzrp(transport, start_byte=None, base_timeout=timeout)
    try:
        d.command(dzrp.CMD_INIT, dzrp.init_payload())
    except (OSError, dzrp.DzrpError) as e:
        # Reported here rather than interpolated into the verdict: a line whose
        # length depends on its data cannot be held to the twenty-word budget.
        print("  (H1: connected, but CMD_INIT was not answered: %s)" % e)
        d.close()
        results.add("H1", PASS, "connected to %s:%d in %.0f ms; DZRP did not answer, see H2" % (
            host, port, elapsed_ms))
        return True

    dzrp.send_close_quietly(d)
    results.add("H1", PASS, "connected to %s:%d in %.0f ms, session opened and closed cleanly" % (
        host, port, elapsed_ms))
    return True


# --------------------------------------------------------------------------
# H2 — conformance, delegated
# --------------------------------------------------------------------------


# Checks that are ALREADY red against our own stub in the emulator, with the
# issue that owns each. A red one here is not a hardware finding, and saying so
# is the entire point: somebody at a bench-top with a Next in front of them
# should not spend an evening debugging their WiFi over a defect that reproduces
# identically on a machine that has none.
#
# THIS IS A LABEL, NOT A SUPPRESSION. A listed check still fails, the bench
# still exits non-zero, and `--require INIT,LOOPBACK` is untouched. MEMORY.md is
# explicit that a red check must not be "fixed" by weakening it, and weakening
# it is exactly what a suppression would be.
#
# AN ENTRY MATCHES THE FAILURE, NOT JUST THE CHECK NUMBER. A check has more than
# one way to go red — the documented one and a desync that merely lands on the
# same line — so an entry carries the text it expects to see. Keyed on the check
# number alone, a hardware-only failure would be waved through as "already fails
# in the emulator", which is the one thing this table must never do.
#
# IT IS EMPTY, AND THAT IS A RESULT — TWICE OVER NOW. Its first entry was C2,
# issue #7: cmd_init read the program name until a NUL and ignored the frame's
# length field. Its second was C12, issue #8: CMD_PAUSE was routed to
# cmd_not_supported, so the frame was consumed and nothing was sent where the
# spec requires a Length=1 response. Both landed, both checks went green on
# their own, and both entries went with them, exactly as this comment said they
# would. The mechanism stays for the next one.
#
# With those fixed the emulator bench is green in full, so ANY red on a Next is
# now a hardware finding by construction — there is no longer a known-red to hide
# behind. That is the state this table exists to make legible.
#
# THE SENTINEL BELOW IS LOAD-BEARING. main() decides whether a non-zero exit
# deserves its "nothing here is the hardware's fault" note by looking for
# KNOWN_RED_NOTE in every FAIL detail. Change the string in one place only.
KNOWN_RED = {}

KNOWN_RED_NOTE = "not a hardware finding"


def classify(fail_lines):
    """Split conformance FAIL lines into (known-red, novel), by code AND text."""
    known, novel = [], []
    for line in fail_lines:
        fields = line.split()
        code = fields[1] if len(fields) > 1 else "?"
        entry = KNOWN_RED.get(code)
        if entry and entry["signature"] in line:
            known.append(code)
        else:
            novel.append(code)
    return known, novel


def h2_conformance(remote, results, extra_args):
    """Run conformance.py as a subprocess and adopt its verdict.

    Deliberately a subprocess rather than an import. That suite owns what DZRP
    correctness means and has its own notion of UNSUPPORTED versus FAIL; the
    hardware bench should inherit that judgement wholesale rather than form a
    second opinion which could drift from it.
    """
    cmd = [sys.executable, CONFORMANCE, "--remote", remote,
           "--expect-preamble", "none", "--require", "INIT,LOOPBACK"] + extra_args
    print("\n--- conformance.py ---", flush=True)
    # STREAM IT, do not collect it. This used to be subprocess.run(...PIPE)
    # with the whole transcript replayed afterwards, which meant the suite
    # appeared to hang for its entire duration and then produced everything at
    # once — and one of its checks deliberately waits out a 25-second timeout.
    # The output is still accumulated, because classify() needs it, but the
    # user sees each verdict as it lands.
    #
    # FORCE_COLOR because the child's stdout is this pipe, so it would turn
    # colour off; we re-enable it only when OUR output is a terminal, and
    # classify() strips the codes before matching so the parser never sees them.
    env = dict(os.environ)
    if sys.stdout.isatty() and not os.environ.get("NO_COLOR"):
        env["FORCE_COLOR"] = "1"

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, bufsize=1, env=env)
    captured = []
    for line in proc.stdout:
        print(line, end="", flush=True)
        captured.append(line.rstrip("\n"))
    proc.wait()
    print("--- end conformance.py ---\n", flush=True)

    if proc.returncode == 0:
        results.add("H2", PASS, "the DZRP conformance suite passed in full")
        return
    if proc.returncode == 2:
        results.add("H2", FAIL, "the suite could not talk to the remote at all")
        return

    fail_lines = [strip_ansi(line) for line in captured
                  if strip_ansi(line).startswith("FAIL ")]
    known, novel = classify(fail_lines)

    # BOTH BRANCHES BELOW ARE DELIBERATELY OVER THE ~20-WORD BUDGET when more
    # than a couple of checks are red: they name every failing check by id, so
    # the worst case — all 15 conformance checks red — is a 38-word detail and
    # a 27-word one respectively. Naming them is the entire value of adopting the
    # suite's verdict rather than a bare "the suite failed": which checks went
    # red is what says whether this is one command or a dead transport, and
    # the ids are what a reader greps for next. Same reasoning as H3's
    # composite below. Pre-existing; measured 2026-08-06.
    if known and not novel:
        results.add("H2", FAIL, "%s already red in the emulator (see KNOWN_RED) — %s"
                                % (", ".join(known), KNOWN_RED_NOTE))
    elif novel:
        results.add("H2", FAIL, "%s failed; %s not known-red, so new on this remote"
                                % (", ".join(known + novel), ", ".join(novel)))
    else:
        results.add("H2", FAIL, "the suite exited %d; its own output above is the detail"
                                % proc.returncode)


# --------------------------------------------------------------------------
# H3 — the connection id, on real firmware
# --------------------------------------------------------------------------


def find_stray(conns, missing_index, payload, seconds=3.0):
    """Where did connection `missing_index`'s reply actually go?

    Called only when a connection got no answer. It asks every OTHER open
    connection whether something is sitting unread on it, and says which of two
    different bugs that indicates:

      * ANOTHER CONNECTION HAS IT — the stub sent the reply to the wrong
        connection id. The `+IPD` header was parsed but the id was not carried
        through to the `AT+CIPSEND`, or was overwritten between the two.
      * NOBODY HAS IT — the stub never produced a reply at all, so the command
        did not reach the handler. The `+IPD` for it was lost, or consumed as
        payload belonging to the previous frame.

    Both look identical from the connection that asked, which is why this
    existed as a gap: H3 could report the symptom and never distinguish the
    cause. On hardware, 2026-08-05, it reported "no reply" three runs running
    and could say nothing more.

    Deliberately read-only and best-effort: a probe that cannot answer must not
    turn a clear FAIL into an exception. Every failure path here returns a
    sentence rather than raising.
    """
    findings = []
    for j, other in enumerate(conns):
        if j == missing_index:
            continue
        try:
            other.t.set_timeout(seconds)
            seq, body = other._read_frame()
        except Exception as e:                      # noqa: BLE001 — diagnosis only
            findings.append("connection %d had nothing unread" % (j + 1))
            continue
        if body == payload:
            findings.append("connection %d IS HOLDING IT (%d bytes): wrong id"
                            % (j + 1, len(body)))
        else:
            findings.append("connection %d held an unrelated %d-byte frame" % (j + 1, len(body)))

    if not findings:
        return "no other connection to ask"

    joined = "; ".join(findings)
    if "IS HOLDING IT" in joined:
        return joined
    return joined + ", so nothing was sent at all"


# How long to pause before the second exchange when the first attempt failed.
# Long enough to outlast a SEND OK round trip on the UART by a wide margin,
# short enough that a run does not drag. Only ever paid on the failing path.
H3_DELAY = 1.0


def h3_attempt(conns, delay):
    """One pass of the two-connection exchange. Returns (ok, detail).

    `delay` is inserted BEFORE the second connection's exchange. At 0 this is
    the adversarial ordering that fails on hardware; non-zero is the control
    that says whether the failure is a timing window.
    """
    payloads = [bytes([0x11]) * 24, bytes([0x22]) * 24]
    for i, (d, payload) in enumerate(zip(conns, payloads)):
        if i and delay:
            time.sleep(delay)
        try:
            body = d.command(dzrp.CMD_LOOPBACK, payload)
        except dzrp.DzrpError:
            # The exception text is dropped on purpose: find_stray below says
            # which of the two bugs this is, which is the part worth the words.
            return False, ("connection %d got no reply; %s"
                           % (i + 1, find_stray(conns, i, payload)))
        if body != payload:
            return False, ("connection %d got %d bytes back, not its own payload"
                           % (i + 1, len(body)))
    # The result, and nothing after it. What it MEANS — that the +IPD id is read
    # from the header rather than assumed — is explanation, and lives in
    # doc/HARDWARE-TESTING.md where H3 is described (user, 2026-08-05).
    return True, "two simultaneous connections each got their own payload back"


def h3_connection_id(host, port, timeout, results):
    """Two connections open at once, each given its own distinct payload.

    THE QUESTION THIS ANSWERS. The stub reads the connection id out of the
    `+IPD,<id>,<len>:` header and echoes it back on `AT+CIPSEND=<id>,<len>`.
    MEMORY.md records that jnext numbers inbound connections from 1 because it
    reserves slot 0 for outbound `AT+CIPSTART` — and says in the same breath
    that this is a **jnext design choice**, that hardware may number
    differently, and that it must not be promoted to a hardware fact without
    measuring it. This measures it.

    WHY TWO CONNECTIONS AND NOT ONE. With one connection there is only one id
    in play, so a stub that ignored the header and hardcoded whatever that id
    happens to be would pass. This is bench check E4's shape, and E4 earned its
    place by being the only check that failed when the id was hardcoded to 1 —
    the other three passed. A wrong id here does not produce an error: it
    produces a reply delivered to the wrong socket, which reads as no error and
    no data, and looks like a DZRP bug rather than a framing one.

    WHAT IT DELIBERATELY DOES NOT DO. The two exchanges are sequential, not
    interleaved: A sends and is read to completion before B sends. Interleaving
    them would test something else entirely — whether a reply can be flushed to
    the wrong connection because a second command arrived and moved
    `esp_conn_id` first — and that is a property of our own buffering, not a
    hardware fact. See doc/HARDWARE-TESTING.md.
    """
    conns, retries = [], 0
    try:
        try:
            for _ in range(2):
                d, r = connect(host, port, timeout)
                conns.append(d)
                retries += r
        except (OSError, dzrp.DzrpError) as e:
            results.add("H3", FAIL, "could not open two simultaneous connections: %s" % e)
            return

        ok, detail = h3_attempt(conns, 0.0)
        if ok:
            results.add("H3", PASS, detail + retry_note(retries))
            return

        # FROM HERE THE H3 LINE IS DELIBERATELY OVER THE ~20-WORD BUDGET this
        # file's checks otherwise keep, and it is the only such line here.
        # Its deepest form joins three facts — which connection got no reply,
        # which other connection is holding the payload, and whether a pause
        # makes it work — and it is exactly that combination that discriminates
        # the SEND OK window from an id bug. Dropping any one of them puts the
        # reader back where this project spent eight hours on 2026-08-05 with
        # nothing but "no reply". See ERRORS.md and doc/HARDWARE-TESTING.md.

        # IT FAILED. Now find out WHY, in the same run, because "no reply" on
        # its own has already cost this project five hypotheses.
        #
        # The suspicion (issue #11) is a timing window rather than a logic
        # error: esp_flush_chunk sends the reply and then waits for the
        # module's SEND OK, and esp_wait_string DISCARDS every byte that is not
        # part of the pattern it is scanning for. A +IPD arriving in that
        # window is destroyed — no error, nothing sent, and the other
        # connection holding nothing.
        #
        # If that is the cause, then simply WAITING before the second exchange
        # must make it work: the window closes once SEND OK has been consumed.
        # So retry on fresh connections with a pause, and let the difference
        # between the two attempts be the evidence.
        first = detail
        for d in conns:
            try:
                d.close()
            except Exception:
                pass
        conns = []
        try:
            for _ in range(2):
                d, _r = connect(host, port, timeout)
                conns.append(d)
        except (OSError, dzrp.DzrpError) as e:
            results.add("H3", FAIL, "%s; the delayed retry could not reconnect (%s)"
                                    % (first, e))
            return

        # The second attempt's own detail is not printed: with the delay in
        # place the interesting fact is simply whether it worked, and the three
        # outcomes below say which. doc/HARDWARE-TESTING.md carries the
        # mechanism (esp_flush_chunk's SEND OK window) that used to be inlined
        # into this string.
        ok2, _detail2 = h3_attempt(conns, H3_DELAY)
        if ok2:
            results.add("H3", FAIL, "%s; but a %.1fs pause fixes it — a timing window"
                                    % (first, H3_DELAY))
        else:
            results.add("H3", FAIL, "%s; and a %.1fs pause does not fix it"
                                    % (first, H3_DELAY))
    finally:
        for d in conns:
            try:
                d.close()
            except Exception:
                pass


# --------------------------------------------------------------------------
# H4 / H5 — the two numbers these checks moved from estimate to verified
# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# H7 — asynchronous break, milestone M2's acceptance criterion
# --------------------------------------------------------------------------


def run_pause_client(host, port, timeout, no_pause):
    """One run of pause-running.py, streamed, with its lines kept for parsing."""
    env = dict(os.environ)
    env["DZRP_HOST"] = host
    env["DZRP_PORT"] = str(port)
    env["DZRP_TIMEOUT"] = str(timeout)
    env["W8_NO_PAUSE"] = "1" if no_pause else "0"
    proc = subprocess.Popen([sys.executable, PAUSE_RUNNING],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, bufsize=1, env=env)
    lines = []
    for line in proc.stdout:
        print("    " + line.rstrip(), flush=True)
        lines.append(strip_ansi(line.rstrip()))
    proc.wait()
    return proc.returncode, lines


def pause_verdict(lines):
    """(ok, detail) from the client's RESULT line, or (None, "") if it rendered none."""
    for line in lines:
        if line.startswith("RESULT pause OK"):
            return True, line[len("RESULT pause OK"):].strip()
        if line.startswith("RESULT pause BAD"):
            return False, line[len("RESULT pause BAD"):].strip()
    return None, ""


def h7_async_break(host, port, timeout, results):
    """A FREELY RUNNING DEBUGGEE IS STOPPED FROM THE PC — on silicon.

    DELEGATED to test/dzrp/pause-running.py, for H2's reason: that client is
    bench check W8 and owns what M2's acceptance criterion means, so the
    hardware bench inherits its judgement rather than forming a second one
    which could drift. It is host-parameterised already, so nothing about it
    needed changing to point it at a Next.

    WHAT ONLY HARDWARE CAN SETTLE HERE, and it did on 2026-08-11. The Copper
    raising a Multiface NMI at 50 Hz was jnext's word alone — T5 and T9 are the
    emulator's — as was the poll's restoration of MMU slot 7 and the NextREG
    select latch on a machine where the debuggee is real. This project has twice
    been caught by the emulator sitting on the safe side of reality, which is
    why this check exists rather than the emulator's green being the answer.
    First hardware run: PASS, with the control silent, PC at the fixture's spin
    and SP its own; NR 0xC0 read 0x0A, so the stackless branch of
    save_nmi_return_address is established on silicon rather than in jnext.

    THE CONTROL RUNS FIRST, AND ITS VERDICT IS FOLDED INTO THIS ONE. With
    --no-pause the client does everything except send CMD_PAUSE, and nothing
    may come back: without that, a green here would not say the PAUSE caused
    the break rather than the debuggee stopping by itself or never running.
    Same argument W3 makes for C10 in the emulator.

    THE ORDER IS NOT ARBITRARY. The control leaves a debuggee running free —
    it never pauses it — and on hardware there is no "the emulator run ends" to
    clean that up. What recovers it is the control's own HANG-UP: the module's
    `<id>,CLOSED` is traffic, so the poll breaks in, finds no command, times out
    and reaches drain_main. That still depends on the thing being tested — a
    machine whose poll is dead keeps running the debuggee, never answers the
    check's CMD_INIT, and fails the real check rather than passing a vacuous
    control, which is the direction that fold has to fail in.

    AND THE CHECK WAITS FOR THAT RECOVERY TO FINISH, which until 2026-11-29 it
    did not. This docstring used to say the NEXT client's first byte recovered
    the machine, and that is only one of three outcomes, chosen by how soon the
    check connects after the control hangs up. Measured on a real Next, build
    00.F1, sweeping that gap:
      ~0 s (a bare subprocess start)  the check's CMD_INIT is the waking command,
                                      answered and FOLLOWED by an NTF_PAUSE —
                                      which pause-running.py then mistook for
                                      the pause's own: H7a red, 3 of 3
      0.12 s, 0.18 s                  the CMD_INIT lands in drain_main's 100 ms
                                      drain and is discarded: no answer, exit 1,
                                      the stub idle in main_loop — the 4th run
      0.25 s, 0.5 s                   recovered first: clean, H7a green
    The window is the stub's: ~97 ms of RX scan after the last byte, then
    transport_drain's 100 ms of quiet. CONTROL_SETTLE is several times that, so
    the check starts against a stub that is idle, not halfway through either.

    IT RUNS AFTER H3-H6's SUBJECTS AND BEFORE THE TEARDOWN. A stranded debuggee
    would poison anything that followed, and read_screen_then_close's docstring
    forbids anything running after it. If this check fails and leaves the Next
    unresponsive, the M1 button is the recovery — which is exactly the
    limitation M2 exists to remove, and the reason a red here is worth a
    hardware evening.
    """
    print("\n--- pause-running.py: control, then the check ---", flush=True)
    rc_control, lines_control = run_pause_client(host, port, timeout, no_pause=True)
    ok_control, why_control = pause_verdict(lines_control)

    time.sleep(CONTROL_SETTLE)

    rc_check, lines_check = run_pause_client(host, port, timeout, no_pause=False)
    ok_check, why_check = pause_verdict(lines_check)
    print("--- end pause-running.py ---\n", flush=True)

    h7_pause_row(rc_control, ok_control, why_control, rc_check, ok_check, why_check,
                 results)
    h7_riders(lines_check, results)


def h7_pause_row(rc_control, ok_control, why_control, rc_check, ok_check, why_check,
                 results):
    """H7's own row: W8's verdict, with the control folded in. Unchanged in meaning."""
    if ok_control is None:
        results.add("H7", FAIL, "the control run rendered no verdict (exit %d); "
                                "nothing was judged" % rc_control)
        return
    if ok_check is None:
        results.add("H7", FAIL, "the check run rendered no verdict (exit %d); the "
                                "debuggee may still be running — press M1" % rc_check)
        return
    if not ok_check:
        # Deliberately over the ~20-word budget when the client joins several
        # faults, for C10's and C11's reason: a broken asynchronous break fails
        # on several independent axes at once and each one is load-bearing.
        results.add("H7", FAIL, why_check)
        return
    if not ok_control:
        results.add("H7", FAIL, "the break is not the pause's: %s" % why_control)
        return
    results.add("H7", PASS, "CMD_PAUSE stopped a freely running debuggee, and the "
                            "control saw nothing")


# H7a and H7b: W11 and W12, which ride on H7's one pause exactly as they ride on
# W8's in run-dzrp-stub.sh. (tag, RESULT key, what a missing line means, PASS text).
H7_RIDERS = (
    ("H7a", "order",
     "no notification was seen, so the order was never judged",
     "a poll break answers CMD_PAUSE before it sends NTF_PAUSE (#48)"),
    ("H7b", "tmpbp",
     "the client never reached the read, so nothing was judged",
     "a manual break takes the step's unreached temporary breakpoint out (#45)"),
)


def rider_verdict(lines, key):
    """(ok, detail) from the check run's `RESULT <key>` line, or (None, "")."""
    for line in lines:
        for word, ok in (("OK", True), ("BAD", False)):
            head = "RESULT %s %s" % (key, word)
            if line == head or line.startswith(head + " "):
                return ok, line[len(head):].strip()
    return None, ""


def h7_riders(lines_check, results):
    """W11 AND W12 ON SILICON: the two subjects issue #48 and #45 added to the pause.

    pause-running.py prints `RESULT order` and `RESULT tmpbp` beside W8's own
    `RESULT pause`, and until this function nothing on the hardware bench read
    them — so a real Next could send NTF_PAUSE first, or keep the step's RST 0,
    and the run would still report H7 green. The semantics are run-dzrp-stub.sh's
    W11 and W12, copied rather than reinvented, so the two benches cannot disagree
    about what a verdict means:

      * judged from the CHECK run only. The control sends no CMD_PAUSE, so it
        prints neither line, and that is not a fault.
      * NOT gated on H7. The client prints both before W8's verdict, and a red H7
        with a green H7a is still a statement about the order the stub used.
      * A MISSING LINE IS A FAIL, never a pass. The client omits both when it
        returns early — no response to CMD_PAUSE, no notification — and silence
        there means nothing was judged, which must not read as green.

    SUB-ROWS, NOT H8/H9, deliberately. Both are judged off H7's single pause and
    neither has a run of its own, which is the E4a/E4b shape rather than a new
    check; and new top-level ids would have to be threaded through CLAUDE.md's
    register for two rows that cannot run without H7. The ids H1-H7 are unmoved.

    W13 (`RESULT initstate`) is NOT judged here, and is never printed in this
    bench's runs: it needs W13_WAKE_INIT and the address of prgm_state, which
    comes from the build's label table, and nothing over the socket can prove the
    ROM on the Next is that build. A wrong address would read some other byte and
    report it as a verdict.
    """
    for tag, key, missing, passed in H7_RIDERS:
        ok, why = rider_verdict(lines_check, key)
        if ok is None:
            results.add(tag, FAIL, "precondition: %s" % missing)
        elif not ok:
            results.add(tag, FAIL, why)
        else:
            results.add(tag, PASS, passed)


def read_screen_then_close(host, port, timeout, results):
    """Read the Next's own screen, then send a bare CMD_CLOSE.

    TWO JOBS ON ONE CONNECTION, deliberately: this used to be
    `leave_session_closed`, which opened a connection purely to close the
    session, and the screen reading is free on the way past.

    THE CLOSE IS FOR THE MACHINE'S SCREEN. Issue #14's status line reports the
    last session event the stub actually observed, so a bench whose final act
    is H5's connection leaves a Next reporting a session that ended — accurate,
    and confusing to walk up to. It is NOT a check: C15 in the conformance suite
    already asserts CMD_CLOSE is answered and that the remote serves on
    afterwards.

    WHAT IT WOULD SAY WITHOUT THIS CHANGED WITH ISSUE #23, and the reason to
    keep the close did not. It used to be "Session opened - CMD_INIT", left
    standing for ever because nothing observed the client go; the stub now
    watches the module's `<id>,CLOSED` and would read "Session lost - client
    gone" instead. Both are true statements about a run that finished normally,
    and neither is what a person walking up to the machine should have to
    interpret.

    THE READ MUST COME FIRST, and not only because the close ends the session:
    `cmd_close` answers and then leaves through `jp main`, which repaints, so a
    read afterwards would be of a screen this teardown had just changed.

    H6 IS A MEASUREMENT, NOT A CHECK, for the same reason H4 and H5 are. An
    error on that screen is not necessarily a fault — a client disconnecting
    while the stub is idle leaves `Last Error: RX Timeout` behind by design
    (MEMORY.md, issue #16), and this bench has just disconnected many. What the
    row is for is that the text is now RECORDED rather than remembered, so
    `TX Timeout` or `No WiFi address` can be told apart from that benign one.

    Nothing may follow this: a later CMD_INIT would reopen the session it just
    closed, and would clear `last_error` as well.
    """
    try:
        d, _ = connect(host, port, timeout)
    except (OSError, dzrp.DzrpError) as e:
        print("  (teardown: could not reconnect to read the screen and close: %s)" % e)
        results.add("H6", SKIP, "the screen could not be read: no connection at teardown")
        return
    results.add("H6", MEASURED, screen.observe(d))
    dzrp.send_close_quietly(d)


def h4_latency(host, port, timeout, results, samples):
    """Round-trip time for a small CMD_LOOPBACK, reported as a distribution.

    The plan budgets "10-100 ms per round trip", and Appendix A filed it as an
    ESTIMATE until 2026-08-05, when this check's own numbers moved it to
    verified. One number is not a measurement of a WiFi link, so this reports
    min/median/max: the spread is the part that decides whether stepping is
    comfortable, and DeZog spends one round trip per single step.
    """
    try:
        d, retries = connect(host, port, timeout)
    except (OSError, dzrp.DzrpError) as e:
        results.add("H4", SKIP, "could not connect: %s" % e)
        return
    try:
        payload = b"\x5a" * 8
        times = []
        for _ in range(samples):
            started = time.monotonic()
            try:
                body = d.command(dzrp.CMD_LOOPBACK, payload)
            except dzrp.DzrpError as e:
                results.add("H4", SKIP, "loopback failed after %d samples: %s" % (len(times), e))
                return
            if body != payload:
                results.add("H4", SKIP, "loopback returned wrong data; read H2 for that")
                return
            times.append((time.monotonic() - started) * 1000.0)

        results.add("H4", MEASURED, "%d samples: min %.1f, median %.1f, max %.1f ms%s"
                                    % (len(times), min(times), statistics.median(times),
                                       max(times), retry_note(retries)))
    finally:
        d.close()


def h5_throughput(host, port, timeout, results, nbytes):
    """Bytes per second through a large CMD_LOOPBACK.

    Appendix A filed ESP TCP throughput as an ESTIMATE ("tens of KB/s") until
    this check measured it on 2026-08-05, and the plan works out 115200 baud
    as roughly 11.5 KB/s, making a 64 KB read about six seconds. A loopback
    moves the payload TWICE — out and back — so the figure reported here is
    the round-trip rate, and the one-way rate is stated beside it rather than
    left for the reader to halve.

    The size crosses jnext's 2048-byte +IPD split several times over. On
    hardware the module's own framing is whatever it is, which is the point:
    this is the first time the reassembly path meets a splitter we did not
    write.
    """
    timeout = max(timeout, 60.0)
    try:
        d, retries = connect(host, port, timeout)
    except (OSError, dzrp.DzrpError) as e:
        results.add("H5", SKIP, "could not connect: %s" % e)
        return
    try:
        payload = bytes((i * 7 + 3) & 0xFF for i in range(nbytes))
        started = time.monotonic()
        try:
            body = d.command(dzrp.CMD_LOOPBACK, payload)
        except dzrp.DzrpError as e:
            results.add("H5", SKIP, "%d-byte loopback failed: %s" % (nbytes, e))
            return
        elapsed = time.monotonic() - started

        if body != payload:
            results.add("H5", FAIL, "%d bytes did not survive the round trip; %d came back"
                                    % (nbytes, len(body)))
            return
        if elapsed <= 0:
            results.add("H5", SKIP, "elapsed time too small to divide by")
            return

        results.add("H5", MEASURED, "%d bytes in %.2f s: %.1f KB/s round trip, %.1f KB/s "
                                    "one way%s" % (nbytes, elapsed,
                                                   (nbytes * 2) / elapsed / 1024.0,
                                                   nbytes / elapsed / 1024.0,
                                                   retry_note(retries)))
    finally:
        d.close()


# --------------------------------------------------------------------------


# WHAT A GREEN RUN OF THIS BENCH DOES NOT ESTABLISH used to be printed here, as
# a thirty-line UNCOVERED block after the summary. It is documentation, not
# harness output, and it now lives in doc/HARDWARE-TESTING.md under "What a green
# run does NOT establish" — where it can be read, revised and cited, instead of
# being scrolled past at the end of every run.


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", required=True,
                    help="the Next's IP address (there is no discovery; the stub's "
                         "connect-string UI shows it, but a human has to read and type it)")
    ap.add_argument("--port", type=int, default=11000,
                    help="DeZog's cspect default, and what the stub listens on (default: 11000)")
    ap.add_argument("--timeout", type=float, default=15.0,
                    help="seconds; generous, because a WiFi link is not a socket on localhost")
    ap.add_argument("--latency-samples", type=int, default=20)
    ap.add_argument("--throughput-bytes", type=int, default=4096,
                    help="CMD_LOOPBACK payload for H5 (spec caps it at 8192)")
    ap.add_argument("--skip-async-break", action="store_true",
                    help="skip H7. It leaves a debuggee running between its two "
                         "runs, so a machine whose poll is dead needs an M1 press "
                         "to come back; everything above it is unaffected.")
    ap.add_argument("--skip-conformance", action="store_true",
                    help="skip H2 when it has already been run separately")
    args, extra = ap.parse_known_args()

    remote = "tcp:%s:%d" % (args.host, args.port)
    print("dezogif_ng hardware bench — %s" % remote)
    print("Started %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))

    results = Results()

    if not h1_listener(args.host, args.port, args.timeout, results):
        # DERIVED, not written down, for the reason in Results' own docstring:
        # this sentence used to say "four" beside a tuple that a later check
        # could lengthen without anyone noticing — which is the headless
        # bench's hardcoded "5/5" in a second costume.
        skipped = ("H2", "H3", "H4", "H5", "H7") + tuple(t for t, _, _, _ in H7_RIDERS)
        for tag in skipped:
            results.add(tag, SKIP, "nothing was listening; this check was NOT run")
        print("\nH1 failed, so nothing below it ran. The checks above are not %d "
              "findings — they are one." % len(skipped))
        print("\nThings to check at the machine, in order: the WiFi ROM (not the UART one) "
              "is installed as the Multiface ROM; the M1 button has been pressed once since "
              "power-on; the Next is associated (doc/WIFI-SETUP.md); the IP is the one passed "
              "here; nothing else on the machine has taken the ESP.")
        return 1

    if args.skip_conformance:
        results.add("H2", SKIP, "skipped at the caller's request")
    else:
        h2_conformance(remote, results, extra)

    h3_connection_id(args.host, args.port, args.timeout, results)
    h4_latency(args.host, args.port, args.timeout, results, args.latency_samples)
    h5_throughput(args.host, args.port, args.timeout, results, args.throughput_bytes)

    # H7 before the teardown, not after: read_screen_then_close's docstring
    # forbids anything following it, and a stranded debuggee would poison
    # whatever ran next. H6's own reading is unharmed — it is a MEASUREMENT
    # that already expects this bench's many disconnects to have left an
    # `RX Timeout` behind.
    if args.skip_async_break:
        results.add("H7", SKIP, "skipped at the caller's request")
        for tag, _, _, _ in H7_RIDERS:
            results.add(tag, SKIP, "skipped with H7, whose pause it rides on")
    else:
        h7_async_break(args.host, args.port, args.timeout, results)

    # Read the screen, then leave the machine saying the session is closed.
    # H3-H5 run AFTER the conformance delegation and each open connections of
    # their own, so the suite's own teardown is not the last thing this bench
    # does — without this, a completed hardware run leaves the Next reporting a
    # session that ended, which since issue #23 reads "Session lost - client
    # gone" where it used to read "Session opened - CMD_INIT". H6 is taken on
    # the same connection, before the close repaints.
    read_screen_then_close(args.host, args.port, args.timeout, results)

    total = len(results.rows)
    print("\n%d passed, %d failed, %d measured, %d skipped of %d" % (
        results.count(PASS), results.count(FAIL), results.count(MEASURED),
        results.count(SKIP), total))

    # A non-zero exit whose only cause is a defect that reproduces in the
    # emulator would otherwise read, at a bench-top, as "the hardware failed".
    #
    # THE SENTINEL IS KNOWN_RED_NOTE, not a copy of the wording. h2_conformance
    # builds that detail from the same constant, so shortening one cannot
    # silently detach it from the other — which is what a literal string here
    # would have allowed the moment the detail was reworded.
    if results.failed() and all(KNOWN_RED_NOTE in d
                                for _, s, d in results.rows if s == FAIL):
        print("\nThe only failure already fails in the emulator: nothing here is wrong with "
              "the hardware. The exit code stays non-zero — labelled, not suppressed.")

    return 1 if results.failed() else 0


if __name__ == "__main__":
    sys.exit(main())
