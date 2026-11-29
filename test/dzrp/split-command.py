#!/usr/bin/env python3
"""W5's fixture — a command split across `+IPD` frames while a second client speaks.

THE DEFECT THIS EXISTS FOR (issue #13). Three handlers send their response
header and THEN read payload bytes: `cmd_get_tbblue_reg`, `cmd_set_breakpoints`
and `cmd_restore_mem`. If the command's payload does not all arrive in one
`+IPD` frame, those reads run through `esp_require_payload`, which takes the
NEXT frame off the wire — from whichever connection it belongs to — and writes
`esp_conn_id` on the way past. Two things then go wrong at once:

  1. **the reply is addressed to the wrong socket**, because the buffered
     response is flushed with an `AT+CIPSEND=<id>` carrying the id of whoever
     spoke last; and
  2. **the command's remaining payload is read out of the other client's
     frame** — for `cmd_set_breakpoints` that is breakpoint addresses assembled
     from two clients' bytes and then written into the debuggee as `RST 0`.

THE SHAPE. Connection A writes the six header bytes of a `CMD_GET_TBBLUE_REG`
and stops; connection B writes a whole `CMD_LOOPBACK`; then A writes its one
remaining payload byte, the register number. The module frames those as three
`+IPD`s in that order, so the stub meets B's frame exactly where A's payload
should have been.

`CMD_GET_TBBLUE_REG` is the reproducer because it makes both failure modes
observable in one byte. Its payload is a register NUMBER and its response is
that register's VALUE, so a spliced payload does not merely corrupt something
out of sight — it comes back on the wire as the wrong register's value. The
byte B's frame would supply is B's own length LSB, which is chosen here (see
WRONG_REG) and read cleanly beforehand, so the two possible answers are known
in advance and are asserted to differ. Without that the check would be
comparing a value against itself.

WHAT EACH ASSERTION IS FOR, since one fix does not cover both:

  * "A's reply reached A"  — failure mode 1. A latch of the connection at the
    first byte of a response is enough for this on its own.
  * "A's reply carries register RIGHT_REG's value" — failure mode 2. A latch
    does nothing for this: the payload really was read from B's frame, and the
    correctly-addressed reply then carries the wrong register's value.
  * "B's own command is still answered, in full and in sync" — the other half
    of mode 2. B's frame must not be half-consumed as somebody else's payload.

Exit 0 if all of that holds, 1 otherwise, with the reason on stdout.
"""
import os
import re
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dzrp  # noqa: E402

HOST = os.environ.get("DZRP_HOST", "127.0.0.1")
PORT = int(os.environ.get("DZRP_PORT", "11000"))
TIMEOUT = float(os.environ.get("DZRP_TIMEOUT", "15"))

# THE THREE WRITES ARE PACED BY THE MODULE'S OWN LOG, NOT BY A CLOCK (issue
# #49, 2026-11-29). Each write waits until jnext reports that the previous one
# has been framed: A's header must be logged as a 6-byte `+IPD` on A's cid
# before B writes, and B's command as a 15-byte one on B's cid before A sends
# its last byte. With nothing else buffered at either moment, the module has
# exactly one thing to frame each time, so the 6/15/1 shape is produced by
# construction rather than won from a race.
#
# THIS REPLACES DZRP_SPLIT_GAP, A FIXED 8 ms SLEEP BETWEEN THE WRITES, and the
# reason is the mechanism the bench measured rather than the number: jnext's
# frame_ipd() frames only when the guest-bound wire is quiet, and under jnext
# 1.4.x that wire drains in bursts of one emulated frame (~20 ms) whose timing
# follows host load. Whenever the wire stayed busy longer than 8 ms, A's header
# and B's command were both buffered at one quiet moment, B (the lower cid) was
# framed first, and the split collapsed into 15/7 or 15/6/1 — measured staging
# in 8 of 28 attempts one afternoon and 0 of 9 under a later review. A sleep
# cannot be made right against a clock it does not see; waiting on the frame it
# is waiting for can. Raising the gap was the refused alternative (it is tuning
# a race), and the gap's own upper edge — the stub's per-byte RX budget — still
# applies to the waits below: they are measured and printed every run.
#
# WAIT is a bound, not a pace: a module that never frames what it was sent
# makes the fixture stop with the reason, rather than hang or carry on.
FRAME_LOG = os.environ.get("DZRP_SPLIT_LOG", "")
WAIT = float(os.environ.get("DZRP_SPLIT_WAIT", "5"))

# The register A asks for, and the register a spliced payload would ask for
# instead. WRONG_REG is not a free choice: it is the low byte of B's frame
# length, i.e. the first byte of B's command, which is the byte the stub would
# read as A's payload. B's payload is sized to make it so.
RIGHT_REG = 0x00        # machine ID
WRONG_REG = 0x09        # peripheral 4 setting
B_PAYLOAD = bytes([0x5A]) * WRONG_REG


class Staging(Exception):
    """The three frames could not be put on the wire in the order W5 needs."""


class FrameLog:
    """jnext's `+IPD` framing lines, read as the emulator writes them.

    Both log formats, as the bench reads them (see W4's comment in
    run-dzrp-stub.sh): before jnext 1.1.39 a frame was logged as
    `+IPD,<cid>,<len>`, since then as `+IPD framing <len> byte(s) on cid <cid>`.
    Only lines appended after this object was made are seen, and only whole
    lines: jnext may be caught half way through writing one.
    """
    PATTERN = re.compile(rb'\+IPD,(\d+),(\d+)|\+IPD framing (\d+) byte\(s\) on cid (\d+)')

    def __init__(self, path):
        self.f = open(path, "rb")
        self.f.seek(0, os.SEEK_END)
        self.partial = b""
        self.queue = []

    def _poll(self):
        data = self.f.read()
        if not data:
            return
        data = self.partial + data
        lines = data.split(b"\n")
        self.partial = lines.pop()
        for line in lines:
            for m in self.PATTERN.finditer(line):
                if m.group(1):
                    self.queue.append((int(m.group(1)), int(m.group(2))))
                else:
                    self.queue.append((int(m.group(4)), int(m.group(3))))

    def skip(self):
        """Forget every frame logged so far."""
        self._poll()
        self.queue = []

    def next_frame(self, timeout):
        """(cid, length) of the next frame logged, or None after `timeout`."""
        deadline = time.monotonic() + timeout
        while True:
            self._poll()
            if self.queue:
                return self.queue.pop(0)
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.001)


def connect():
    t = dzrp.open_remote("tcp:%s:%d" % (HOST, PORT), timeout=TIMEOUT)
    # Each write must reach the module as its own segment; Nagle would be free
    # to merge A's header with A's payload byte and dissolve the whole subject
    # of this check.
    try:
        t.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    except OSError:
        pass
    d = dzrp.Dzrp(t, start_byte=None, base_timeout=TIMEOUT)
    d.command(dzrp.CMD_INIT, dzrp.init_payload())
    return d


def read_reg(d, reg):
    body = d.command(dzrp.CMD_GET_TBBLUE_REG, bytes([reg]))
    if len(body) != 1:
        raise dzrp.DzrpError(
            "CMD_GET_TBBLUE_REG answered %d payload bytes, expected 1" % len(body))
    return body[0]


def main():
    if not FRAME_LOG:
        print("PRECONDITION: DZRP_SPLIT_LOG is not set, so the writes cannot be "
              "paced by the module's own framing — nothing was tested")
        return 1
    try:
        frames = FrameLog(FRAME_LOG)
    except OSError as e:
        print("PRECONDITION: cannot read the module's log %s (%s) — nothing was "
              "tested" % (FRAME_LOG, e))
        return 1

    def expect(what, cid=None, length=None):
        """The next frame the module logs, which must be the one named."""
        got = frames.next_frame(WAIT)
        if got is None:
            raise Staging("no +IPD was framed within %.1fs of %s" % (WAIT, what))
        if (cid is not None and got[0] != cid) or (length is not None and got[1] != length):
            raise Staging("after %s the module framed %d byte(s) on cid %d, "
                          "expected %s byte(s) on cid %s"
                          % (what, got[1], got[0],
                             "?" if length is None else length,
                             "?" if cid is None else cid))
        return got

    try:
        # B FIRST, AND THAT IS NOT COSMETIC. jnext cuts one `+IPD` per quiet
        # moment and scans its connections in cid order (esp_at.cpp,
        # frame_ipd), so whichever connected first wins a tie. It no longer
        # decides anything — the paced writes below never leave two clients'
        # bytes buffered at once — but it is the order every earlier run of
        # this check used, and keeping it costs nothing.
        #
        # EVERY FRAME IS ACCOUNTED FOR, which is what lets "the next frame
        # logged" mean "the frame for the write just made": each connection's
        # CMD_INIT, then A's two register reads, and nothing else. Anything
        # unexpected stops the fixture with the reason instead of being
        # mistaken for A's header.
        b = connect()
        cid_b = expect("B's CMD_INIT")[0]
        a = connect()
        cid_a = expect("A's CMD_INIT")[0]
        if cid_a == cid_b:
            raise Staging("A and B were both framed on cid %d" % cid_a)
    except Staging as e:
        print("STAGING: %s — nothing was tested" % e)
        return 1
    except Exception as e:
        print("could not open and initialise two connections (%s: %s) — "
              "nothing was tested" % (type(e).__name__, e))
        return 1

    # --- what the two possible answers are, measured rather than assumed -----
    try:
        right = read_reg(a, RIGHT_REG)
        expect("A's first register read", cid_a, 7)
        wrong = read_reg(a, WRONG_REG)
        expect("A's second register read", cid_a, 7)
    except Staging as e:
        print("STAGING: %s — nothing was tested" % e)
        return 1
    except Exception as e:
        print("PRECONDITION: could not read NextREG 0x%02X and 0x%02X cleanly "
              "(%s: %s) — nothing was tested"
              % (RIGHT_REG, WRONG_REG, type(e).__name__, e))
        return 1
    if right == wrong:
        print("PRECONDITION: NextREG 0x%02X and 0x%02X both read 0x%02X, so a "
              "spliced payload would be indistinguishable from a correct one. "
              "Pick a different RIGHT_REG/WRONG_REG pair."
              % (RIGHT_REG, WRONG_REG, right))
        return 1
    print("NextREG 0x%02X = 0x%02X (what A asks for), 0x%02X = 0x%02X (what B's "
          "frame would supply instead)" % (RIGHT_REG, right, WRONG_REG, wrong))

    # --- the split ----------------------------------------------------------
    a_frame, a_seq = a.build_command(dzrp.CMD_GET_TBBLUE_REG, bytes([RIGHT_REG]))
    b_frame, b_seq = b.build_command(dzrp.CMD_LOOPBACK, B_PAYLOAD)
    assert b_frame[0] == WRONG_REG, (
        "B's frame starts 0x%02X, not 0x%02X — B_PAYLOAD is the wrong size, so "
        "a spliced payload would not ask for WRONG_REG" % (b_frame[0], WRONG_REG))

    # Each write waits for the module to report the previous one framed. A
    # staging failure here stops the fixture BEFORE the verdict: what follows
    # would otherwise judge a shape that never happened. The bench reads the
    # same log and asserts 6/15/1 independently of this.
    try:
        t0 = time.monotonic()
        a.send_raw(a_frame[:6])     # length, sequence number and command ID
        expect("A's 6-byte header", cid_a, 6)
        t1 = time.monotonic()
        b.send_raw(b_frame)         # a whole command, from somebody else
        expect("B's whole command", cid_b, len(b_frame))
        t2 = time.monotonic()
        a.send_raw(a_frame[6:])     # the register number
    except Staging as e:
        print("STAGING: %s — nothing was tested" % e)
        return 1
    # Printed every run because they are what the stub's per-byte RX budget
    # (ESP_RX_WAIT, ~100 ms) is spent against while it waits for A's payload.
    print("staged: A's header framed %.0f ms after it was sent, B's command "
          "%.0f ms after that (cid %d then %d)"
          % ((t1 - t0) * 1000, (t2 - t1) * 1000, cid_a, cid_b))

    failed = False

    try:
        seq, body = a._read_frame()
        if seq != a_seq:
            print("connection A was answered with sequence number %d, not its "
                  "own %d" % (seq, a_seq))
            failed = True
        elif len(body) != 1:
            print("connection A's reply carries %d payload bytes, expected 1"
                  % len(body))
            failed = True
        elif body[0] == wrong:
            print("connection A was answered with NextREG 0x%02X's value "
                  "(0x%02X) instead of 0x%02X's: its payload byte was read out "
                  "of the OTHER connection's frame — issue #13, failure mode 2"
                  % (WRONG_REG, body[0], RIGHT_REG))
            failed = True
        elif body[0] != right:
            print("connection A was answered 0x%02X, which is neither NextREG "
                  "0x%02X (0x%02X) nor 0x%02X (0x%02X)"
                  % (body[0], RIGHT_REG, right, WRONG_REG, wrong))
            failed = True
    except Exception as e:
        print("connection A, which sent the split command, was never answered "
              "(%s: %s) — its reply went somewhere else, which is issue #13, "
              "failure mode 1" % (type(e).__name__, e))
        failed = True

    try:
        seq, body = b._read_frame()
        if seq == a_seq:
            print("connection B received a reply carrying connection A's "
                  "sequence number (%d): A's response was flushed to B — "
                  "issue #13, failure mode 1" % seq)
            failed = True
        elif seq != b_seq:
            print("connection B was answered with sequence number %d, not its "
                  "own %d" % (seq, b_seq))
            failed = True
        elif body != B_PAYLOAD:
            print("connection B's loopback came back as %d bytes and they are "
                  "not its own payload" % len(body))
            failed = True
    except Exception as e:
        print("connection B's own command was never answered (%s: %s) — its "
              "frame was consumed as somebody else's payload"
              % (type(e).__name__, e))
        failed = True

    # --- and the stub is still usable afterwards -----------------------------
    #
    # Not decoration: the fix parks a frame that does not belong to the command
    # in progress, so "the stub stopped serving because something is stuck in
    # its buffer" is a failure this change could newly cause.
    try:
        c = connect()
        echo = bytes([0x77]) * 16
        got = c.command(dzrp.CMD_LOOPBACK, echo)
        if got != echo:
            print("a fresh connection afterwards got %d bytes back and they "
                  "are not its own payload" % len(got))
            failed = True
        c.close()
    except Exception as e:
        print("the stub did not serve a fresh connection after the split "
              "command (%s: %s)" % (type(e).__name__, e))
        failed = True

    for d in (a, b):
        try:
            d.close()
        except Exception:
            pass

    if failed:
        return 1
    print("the split command was answered on its own connection with its own "
          "payload, and the other client's command was answered too")
    return 0


if __name__ == "__main__":
    sys.exit(main())
