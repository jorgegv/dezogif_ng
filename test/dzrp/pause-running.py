#!/usr/bin/env python3
"""Bench check W8: STOP A FREELY RUNNING DEBUGGEE FROM THE PC.

THIS IS MILESTONE M2'S ACCEPTANCE CRITERION AND NOTHING IN THIS PROJECT HAS EVER
DONE IT. dezogif's headline limitation is that you cannot pause a running
program from the PC — you walk over and press the M1 button. Every resume this
suite has ever tested (C10, C11) comes back through a temporary breakpoint the
client planted in advance; the debuggee is stopped because it ran into something
the debugger put there. Here it is stopped because somebody clicked Pause.

THIS FIXTURE INSTALLS THE COPPER LIST ITSELF, WHICH IS WHAT A COPPER-USING
PROGRAM DOES — IT IS NOT THE ONLY WAY ONE GETS THERE, AND THIS COMMENT SAID IT
WAS UNTIL 2026-08-15. The debugger installs a list too, on a FIRST cmd_init, so
an ordinary program needs no source change at all; see
doc/ASYNCHRONOUS-BREAK-DESIGN.md §0.1, and W10, whose three-byte fixture
installs nothing and is the only check that can see the difference. W8's own
fixture arms the Copper, so W8 is green either way and cannot.

What survives is why a Copper-USING program must still carry the two
instructions, and it is the reason the debugger's write is confined to that one
moment: the Copper's 1024-instruction list is write-only (zxnext.vhd:3959-3976,
:3980-3998; no read decode for NR 0x60 or 0x63 at :6286-6287), so nothing can
merge into a list it cannot read, and this fixture's own list overwrites the
debugger's when it runs. So the fixture below is what such a program's start
looks like, and the two instructions are encoded from device/copper.vhd:91-104
rather than from a wiki.

THE SEQUENCE, and why each step is the one it is:

    CMD_INIT                 a session, and it resets the slots to the ZX128
                             layout the fixture's addresses assume.
    CMD_WRITE_MEM            the fixture: enable the MF NMI gate, install the
                             list, then spin. Read back before it is trusted —
                             a fixture that did not land would make everything
                             after it meaningless.
    CMD_SET_REGISTER PC/SP   aim the debuggee at it. SP is the fixture's own,
                             clear of anything else this run touches.
    CMD_CONTINUE, NO         the load-bearing difference from C10. With no
    REACHABLE BREAKPOINT     reachable breakpoint there is NOTHING that can stop
                             this program except an asynchronous break: it spins
                             in `jr $` for ever, and before M2 the only way back
                             was a finger on the M1 button. ONE temporary
                             breakpoint IS planted, at TMPBP_ADDR, which the
                             spin can never reach — that is W12's subject, below.
    (settle)                 the debuggee is left running for a whole second of
                             wall clock, so that "it was still running" is not
                             a claim about a millisecond.
    CMD_PAUSE                the click.
    the Length=1 response    CMD_PAUSE's own answer, which the specification
                             requires (issue #8) — and, since issue #48, BEFORE
                             the notification. That order is W11's subject.
    NTF_PAUSE                it must arrive and carry MANUAL_BREAK.
    CMD_GET_REGISTERS        THE VERDICT: PC must be the fixture's spin and SP
                             its own stack. See below — the PC is NOT in the
                             notification, and reading it from there is what
                             made this check a standing red for a day.
    CMD_READ_MEM TMPBP_ADDR  W12: the unreached temporary breakpoint must be
                             gone, the byte it replaced back in place.
    one further command      the stub must still be serving afterwards.

WHERE THE PC IS, AND WHERE IT IS NOT. `NTF_PAUSE`'s payload is
`[id][reason][bp_addr_lo][bp_addr_hi][bank+1][reason string]`
(src/message.asm:342-362), and `bp_addr` is the address of the BREAKPOINT that
caused the stop. `mf_nmi_button_pressed` passes `ld hl,0` (src/mf.asm:169),
because a manual break — button or poll — has no breakpoint. So those two bytes
are 0x0000 by design, on every remote, for every asynchronous break, and the
2026-08-05 hardware capture of a real M1 press recorded exactly that:
`payload=01 01 00 00 00 00`, with the PC arriving separately as `CMD_GET_REGISTERS`
→ 0x801C (MEMORY.md). The PC comes from `backup.pc`, which
`save_nmi_return_address` writes.

So this check reads the PC where the PC is. It ALSO asserts that `bp_addr` is
zero, which is not decoration: a stub that reported a break as though a
breakpoint had caused it would be lying to the client about why it stopped, and
nothing else here would see it.

AND THE PC IS THE ONE THING THAT EXERCISES THE STACKLESS-NMI LATCH. `backup.pc`
on this path can only come from `save_nmi_return_address`, whose stackless
branch reads NR 0xC2/0xC3 — the pair `zxnext.vhd:2054-2070` latches at every NMI
acknowledge. MEMORY.md 2026-08-05 records that nothing anywhere had ever
distinguished that branch from the stack one: C10 sets `PC` itself, and the
hardware manual break of that evening could have come back correct either way.
Here NR 0xC0 is read back and printed, so a green verdict says WHICH branch ran.

WHY MANUAL_BREAK AND NOT A NEW REASON. BREAK_REASON has three values —
NO_REASON, MANUAL_BREAK, BREAKPOINT_HIT (src/breakpoints.asm:18-20) — and DZRP
defines no fourth for "the client asked". Inventing one would be this remote
encoding its own vocabulary into the protocol, and DeZog's cspect remote already
understands MANUAL_BREAK, which is what a button press reports. A poll break and
a button press are the same event as far as a client is concerned: the program
stopped and nobody's breakpoint did it.

W11: THE RESPONSE BEFORE THE NOTIFICATION (issue #48). DZRP 2.2's CMD_PAUSE:
"The notification must be sent AFTER the CMD_PAUSE response." Until #48 the stub
did the opposite — mf_nmi_button_pressed sent the NTF_PAUSE and cmd_loop then
answered the pending CMD_PAUSE — and this check said so and read either order.
It still READS either order, because a client that insisted on one would
deadlock against a remote doing the other and report a hang instead of the
fault; what it does now is OBSERVE which came first and report it as its own
RESULT line. Dzrp.command collects a notification that arrives before the
response it is waiting for, so "one was already collected when CMD_PAUSE's
response arrived" is exactly "the notification came first".

W12: A MANUAL BREAK TAKES THE STEP'S TEMPORARIES OUT (issue #45). A Step Over
resumes with temporary breakpoints at the step's targets, and the RST 0 path
removes them on its way back in. A pause arrives before either is reached, and
until #45 nothing removed them: the debuggee was left holding 0xC7. So the
CMD_CONTINUE here plants one, at an address the spin can never reach, over a
seeded byte, and after the pause that byte must read back. It cannot bring the
debuggee back, so W8's premise — nothing the debugger planted can stop it —
holds unchanged. What it does NOT show is that the RST 0 was planted at all in
this run: memory cannot be read while the debuggee runs without stopping it.
C10 is what covers planting, through the same set_tmp_breakpoint path and bank,
and the red against the pre-#45 ROM — 0xC7 read back — is itself the proof that
it was planted there.

WHY cmd_pause ITSELF IS UNCHANGED, WHICH IS EASY TO GET WRONG. The break is
caused by the POLL, not by the handler: by the time cmd_loop reads command 7 the
machine is already stopped and send_ntf_pause has already set prgm_state to
PRGM_STOPPED. So cmd_loop still runs only while stopped, there is still nothing
for cmd_pause to pause, and issue #8's two prohibitions — do not touch
prgm_state, do not send a notification — both still hold for the reasons #8
gives them. Verified in the source before relying on it; conformance check C12
covers the same handler in the other state.

THE CONTROL IS IN THE BENCH, NOT HERE. Run with --no-pause the client does
everything except send CMD_PAUSE, and NOTHING must come back: without that, a
green W8 is not evidence that the pause caused the break rather than the
debuggee having stopped on its own, or never having run. It is the same argument
W3 makes for C10. See run-dzrp-stub.sh's PAUSE_RUNNING_CONTROL.

W13 (issue #48, review): THE WAKING COMMAND IS CMD_INIT, NOT CMD_PAUSE. With
W13_WAKE_INIT set the client wakes the running debuggee with a CMD_INIT — a
client re-attaching, which the design doc calls an ordinary path — and then
reads prgm_state out of MAIN_BANK. Since #48 the poll path runs the waking
command BEFORE it notifies; cmd_init leaves PRGM_LOADING, and an NTF_PAUSE that
wrote PRGM_STOPPED after it made the next CMD_CONTINUE skip its "loading
finished" branch (border colour never restored, flashing border never off).
The verdict is the byte itself: PRGM_LOADING passes, PRGM_STOPPED is the defect.
PRGM_STATE_ADDR comes from the build's label table, as W7's addresses do.

W14 (review of #48): THE WAKING COMMAND IS CMD_LOOPBACK, AND IT RIDES ON W13's
RUN. With W14_WAKE_LOOPBACK also set, the client resumes the debuggee W13
stopped and wakes it again with CMD_LOOPBACK, whose handler leaves through
main_loop.continue rather than returning. The verdict is four seeded bytes
above debug_stack.top, which main_loop's frame reached when the poll path's
extra return address left it two bytes high. See wake_with_loopback.

Environment: DZRP_HOST, DZRP_PORT, DZRP_TIMEOUT, W8_NO_PAUSE, W8_RUN_SECONDS,
W13_WAKE_INIT, PRGM_STATE_ADDR, W14_WAKE_LOOPBACK, STACK_TOP_ADDR,
W14_IDLE_SECONDS.
Exit 0 means a verdict was rendered and is on stdout as a RESULT line; 1 means a
precondition stopped the run before that, in which case nothing was judged.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dzrp import (CMD_CONTINUE, CMD_GET_REGISTERS,  # noqa: E402
                  CMD_GET_TBBLUE_REG, CMD_INIT,
                  CMD_LOOPBACK, CMD_PAUSE, CMD_READ_MEM, CMD_SET_REGISTER,
                  CMD_SET_SLOT, CMD_WRITE_MEM,
                  Dzrp, NTF_PAUSE, Timeout, init_payload, open_remote)

HOST = os.environ.get("DZRP_HOST", "127.0.0.1")
PORT = int(os.environ.get("DZRP_PORT", "11000"))
TIMEOUT = float(os.environ.get("DZRP_TIMEOUT", "25"))
NO_PAUSE = os.environ.get("W8_NO_PAUSE", "") not in ("", "0")
RUN_SECONDS = float(os.environ.get("W8_RUN_SECONDS", "1.0"))

# W9: the fixture also points the UART select at the OTHER channel before it
# spins, which is what a debuggee using the Raspberry Pi header's UART does.
# Issue #42 — see UART_SELECT below and transport_esp.asm's poll. W8 and W9 are
# the same run differing in this one flag, so a red here is attributable to the
# select and to nothing else.
STEAL_SELECT = os.environ.get("W9_STEAL_SELECT", "") not in ("", "0")
# W10: build a debuggee that installs NOTHING - no NR 0x06 gate, no Copper list,
# just `di` and a spin. That is the ordinary program Maziac's observation is
# about, and the only fixture that can tell whether the DEBUGGER installed the
# list. With it, W10 is green on a ROM that arms the Copper at CMD_INIT and red
# on one that does not; W8's fixture arms it itself and so passes either way.
NO_COPPER = os.environ.get("W10_NO_COPPER", "") not in ("", "0")
# W13: wake the running debuggee with CMD_INIT instead of CMD_PAUSE.
WAKE_INIT = os.environ.get("W13_WAKE_INIT", "") not in ("", "0")
# W14: after W13, resume the debuggee and wake it with CMD_LOOPBACK. Rides on
# W13's run; see wake_with_loopback.
WAKE_LOOPBACK = os.environ.get("W14_WAKE_LOOPBACK", "") not in ("", "0")
W14_SEED = bytes([0xA5, 0x5A, 0xC3, 0x3C])
W14_IDLE_SECONDS = float(os.environ.get("W14_IDLE_SECONDS", "4"))
PRGM_LOADING = 2
PRGM_STOPPED = 3
# MAIN_BANK borrowed into MMU slot 5, exactly as W7 (nmi-while-stopped.py) and
# C22/C23 do; an address below 0xE000 reaches memory_loop's direct path.
MAIN_BANK = 94
PROBE_SLOT = 5
REGS_PAYLOAD = 37
SLOT_BASE = 29

# Inside 0x8000-0x9FFF, which CMD_INIT maps to bank 4 — the same window
# conformance.py's own fixture uses, and clear of the debugger's slots 6 and 7.
DBG_CODE = 0x8000
DBG_STACK = 0x9F00

# W12's unreachable temporary breakpoint, and the byte seeded under it. Well past
# the longest fixture's spin, so `jr $` can never get there. Not 0xC7.
TMPBP_ADDR = 0x8100
TMPBP_SEED = 0x3C
BP_OPCODE = 0xC7

REG_PC, REG_SP = 0, 1

BREAK_MANUAL = 1

TBBLUE_SELECT = 0x243B
TBBLUE_ACCESS = 0x253B
REG_RESET = 0x02
REG_PERIPHERAL_2 = 0x06
REG_COPPER_DATA = 0x60
REG_COPPER_ADDR_LSB = 0x61
REG_COPPER_CONTROL = 0x62

COPPER_LINE = 100
COPPER_RUN_LOOP = 0x40

# The UART select. Bit 6 picks which of the two UARTs 0x133B/0x143B/0x163B refer
# to; bit 4 clear means this write moves the select and leaves both prescalers
# alone (ports.txt:370-372). 0x40 selects the Pi UART, i.e. the channel the WiFi
# build does NOT own — so this is a debuggee taking a resource the debugger is
# not using, which is the whole point of issue #42.
UART_SELECT = 0x153B
UART_SELECT_OTHER = 0x40


def _w(v):
    return v.to_bytes(2, "little")


def _nextreg(reg, val):
    """Z80N `nextreg reg,val` — ED 91 rr vv."""
    return bytes([0xED, 0x91, reg, val])


# Hand-assembled, one instruction per line. It is the user-program half of the
# asynchronous break and nothing more: set the gate, write the list, run it,
# spin. The WAIT is 0x8000|line and the MOVE is (reg<<8)|value, per
# device/copper.vhd:91-104.
_wait = 0x8000 | COPPER_LINE
_move = (REG_RESET << 8) | 0x08
_COPPER_SETUP = (
    # NR 0x06 |= bit 3 — every MF NMI source is ANDed with it (zxnext.vhd:2090)
    b"\x01" + _w(TBBLUE_SELECT) +               # ld bc,0x243B
    b"\x3E" + bytes([REG_PERIPHERAL_2]) +       # ld a,0x06
    b"\xED\x79" +                               # out (c),a
    b"\x01" + _w(TBBLUE_ACCESS) +               # ld bc,0x253B
    b"\xED\x78" +                               # in a,(c)
    b"\xF6\x08" +                               # or 0x08
    b"\xED\x79" +                               # out (c),a
    # stop the Copper, put the write pointer at index 0
    _nextreg(REG_COPPER_CONTROL, 0x00) +
    _nextreg(REG_COPPER_ADDR_LSB, 0x00) +
    # the list, MSB first
    _nextreg(REG_COPPER_DATA, (_wait >> 8) & 0xFF) +
    _nextreg(REG_COPPER_DATA, _wait & 0xFF) +
    _nextreg(REG_COPPER_DATA, (_move >> 8) & 0xFF) +
    _nextreg(REG_COPPER_DATA, _move & 0xFF) +
    # run it from index 0, looping
    _nextreg(REG_COPPER_CONTROL, COPPER_RUN_LOOP)
)

FIXTURE = (
    b"\xF3" +                                   # di
    (b"" if NO_COPPER else _COPPER_SETUP) +
    # W9 only: take the UART select for our own channel, exactly as a program
    # using the Pi header's UART would. LAST, so that everything above is
    # byte-identical between the two runs and the spin address is the only
    # thing that moves.
    ((b"\x01" + _w(UART_SELECT) +               # ld bc,0x153B
      b"\x3E" + bytes([UART_SELECT_OTHER]) +    # ld a,0x40
      b"\xED\x79")                              # out (c),a
     if STEAL_SELECT else b"") +
    b"\x18\xFE"                                 # jr $   <- the spin
)
SPIN = DBG_CODE + len(FIXTURE) - 2
assert SPIN < TMPBP_ADDR, "W12's temporary breakpoint must be past the spin"


def peek_main_bank(d, addr):
    """One byte of MAIN_BANK at MAIN_SLOT address `addr`, through slot 5.

    The borrow is asserted, as nmi-while-stopped.py's is: a CMD_SET_SLOT that
    did nothing would read the debuggee's bank and report some byte nothing
    writes. Slot 5 is put back from what CMD_GET_REGISTERS reported live.
    """
    body = d.command(CMD_GET_REGISTERS)
    if len(body) != REGS_PAYLOAD:
        raise SystemExit("PRECONDITION CMD_GET_REGISTERS answered %d payload bytes, expected %d"
                         % (len(body), REGS_PAYLOAD))
    was = body[SLOT_BASE + PROBE_SLOT]
    d.command(CMD_SET_SLOT, bytes([PROBE_SLOT, MAIN_BANK]))
    try:
        body = d.command(CMD_GET_REGISTERS)
        if body[SLOT_BASE + PROBE_SLOT] != MAIN_BANK:
            raise SystemExit("PRECONDITION MMU slot %d reads %d after being set to MAIN_BANK: "
                             "the borrow did not take" % (PROBE_SLOT, body[SLOT_BASE + PROBE_SLOT]))
        probe = PROBE_SLOT * 0x2000 + (addr & 0x1FFF)
        got = d.command(CMD_READ_MEM, b"\x00" + _w(probe) + _w(1))
        if len(got) != 1:
            raise SystemExit("PRECONDITION CMD_READ_MEM answered %d bytes, expected 1" % len(got))
        return got[0]
    finally:
        d.command(CMD_SET_SLOT, bytes([PROBE_SLOT, was]))


def main_bank_io(d, addr, data=None, n=1):
    """Read n bytes of MAIN_BANK at MAIN_SLOT address `addr`, or write `data`
    there, through the slot-5 borrow peek_main_bank uses, asserted the same way."""
    body = d.command(CMD_GET_REGISTERS)
    if len(body) != REGS_PAYLOAD:
        raise SystemExit("PRECONDITION CMD_GET_REGISTERS answered %d payload bytes, expected %d"
                         % (len(body), REGS_PAYLOAD))
    was = body[SLOT_BASE + PROBE_SLOT]
    d.command(CMD_SET_SLOT, bytes([PROBE_SLOT, MAIN_BANK]))
    try:
        body = d.command(CMD_GET_REGISTERS)
        if body[SLOT_BASE + PROBE_SLOT] != MAIN_BANK:
            raise SystemExit("PRECONDITION MMU slot %d reads %d after being set to MAIN_BANK: "
                             "the borrow did not take" % (PROBE_SLOT, body[SLOT_BASE + PROBE_SLOT]))
        probe = PROBE_SLOT * 0x2000 + (addr & 0x1FFF)
        if data is not None:
            d.command(CMD_WRITE_MEM, b"\x00" + _w(probe) + data)
            n = len(data)
        got = d.command(CMD_READ_MEM, b"\x00" + _w(probe) + _w(n))
        if len(got) != n:
            raise SystemExit("PRECONDITION CMD_READ_MEM answered %d bytes, expected %d"
                             % (len(got), n))
        return got
    finally:
        d.command(CMD_SET_SLOT, bytes([PROBE_SLOT, was]))


def wake_with_loopback(d, resume):
    """W14: a CMD_LOOPBACK wakes the poll; nothing may be written above the stack.

    The poll path runs the waking command through cmd_one_ended, so a handler has
    TWO return addresses above it where cmd_loop gave it one. cmd_loopback leaves
    by `pop af` / `jp main_loop.continue`, which dropped only one: main_loop then
    ran with its [BC][DE] frame two bytes too high, its `pop bc` reading the word
    AT debug_stack.top and every later turn pushing it back there. That word is
    dead space in MAIN_BANK (the stack sits above the image), so it is seeded,
    and the seed must survive. It is not merely re-written unchanged: C is the
    border timer and is decremented once DE — here the .notify return address,
    tens of thousands — counts out, so W14_IDLE_SECONDS of idling is what makes
    the overwrite visible. The precondition is prgm_state STOPPED afterwards,
    which only the poll break sets: a loopback served without one is not this.
    """
    raw = os.environ.get("STACK_TOP_ADDR", "")
    try:
        top = int(raw, 0)
    except ValueError:
        print("PRECONDITION STACK_TOP_ADDR is not an address: %r" % raw)
        return 1
    if not 0xE000 <= top <= 0xFFFF - len(W14_SEED):
        print("PRECONDITION STACK_TOP_ADDR = 0x%04X is not in MAIN_SLOT" % top)
        return 1
    state_addr = int(os.environ["PRGM_STATE_ADDR"], 0)

    if main_bank_io(d, top, data=W14_SEED) != W14_SEED:
        print("PRECONDITION the seed did not land above debug_stack.top (0x%04X)" % top)
        return 1
    d.notifications.clear()
    d.command(CMD_CONTINUE, resume)
    time.sleep(RUN_SECONDS)
    echo = b"W14-loopback"
    try:
        got = d.command(CMD_LOOPBACK, echo)
    except Timeout:
        print("PRECONDITION no CMD_LOOPBACK echo within %.0fs: it did not wake the "
              "running debuggee" % TIMEOUT)
        return 1
    if got != echo:
        print("PRECONDITION the loopback echoed %r, not %r" % (got, echo))
        return 1
    # Not judged: a loopback-woken break sends no NTF_PAUSE (design doc §0.2).
    print("NOTE %d notification(s) after the loopback" % len(d.notifications))
    time.sleep(W14_IDLE_SECONDS)
    state = main_bank_io(d, state_addr)[0]
    if state != PRGM_STOPPED:
        print("PRECONDITION prgm_state reads %d after the loopback, not STOPPED: the "
              "poll did not break in on it" % state)
        return 1
    now = main_bank_io(d, top, n=len(W14_SEED))
    if now == W14_SEED:
        print("RESULT loopsp OK nothing above debug_stack.top moved after a loopback-woken break")
    else:
        print("RESULT loopsp BAD main_loop wrote above debug_stack.top: %s became %s"
              % (W14_SEED.hex(), now.hex()))
    return 0


def wake_with_init(d):
    """W13: a CMD_INIT wakes the poll; prgm_state must be PRGM_LOADING after."""
    raw = os.environ.get("PRGM_STATE_ADDR", "")
    try:
        addr = int(raw, 0)
    except ValueError:
        print("PRECONDITION PRGM_STATE_ADDR is not an address: %r" % raw)
        return 1
    if not 0xE000 <= addr <= 0xFFFF:
        print("PRECONDITION PRGM_STATE_ADDR = 0x%04X is not in MAIN_SLOT" % addr)
        return 1
    try:
        d.command(CMD_INIT, init_payload(name="dezogif_ng-reattach"))
        ntf = d.wait_notification()
    except Timeout:
        print("PRECONDITION no CMD_INIT response and NTF_PAUSE within %.0fs: the "
              "CMD_INIT did not wake the running debuggee" % TIMEOUT)
        return 1
    if len(ntf) < 2 or ntf[0] != NTF_PAUSE or ntf[1] != BREAK_MANUAL:
        print("PRECONDITION the notification was not a MANUAL_BREAK NTF_PAUSE (%s)"
              % ntf[:2].hex())
        return 1
    state = peek_main_bank(d, addr)
    if state == PRGM_LOADING:
        print("RESULT initstate OK a re-attach's CMD_INIT left prgm_state LOADING (%d)" % state)
    elif state == PRGM_STOPPED:
        print("RESULT initstate BAD the NTF_PAUSE overwrote CMD_INIT's LOADING with "
              "STOPPED (%d)" % state)
    else:
        print("RESULT initstate BAD prgm_state reads %d, neither LOADING nor STOPPED" % state)
    return 0


def main():
    d = Dzrp(open_remote("tcp:%s:%d" % (HOST, PORT), timeout=TIMEOUT),
             start_byte=None, base_timeout=TIMEOUT)

    d.command(CMD_INIT, init_payload(name="dezogif_ng-pause-running"))

    d.command(CMD_WRITE_MEM, b"\x00" + _w(DBG_CODE) + FIXTURE)
    back = d.command(CMD_READ_MEM, b"\x00" + _w(DBG_CODE) + _w(len(FIXTURE)))
    if back != FIXTURE:
        print("PRECONDITION the fixture did not land at 0x%04X (%d of %d bytes match)"
              % (DBG_CODE, sum(1 for a, b in zip(back, FIXTURE) if a == b), len(FIXTURE)))
        return 1

    d.command(CMD_WRITE_MEM, b"\x00" + _w(TMPBP_ADDR) + bytes([TMPBP_SEED]))
    if d.command(CMD_READ_MEM, b"\x00" + _w(TMPBP_ADDR) + _w(1)) != bytes([TMPBP_SEED]):
        print("PRECONDITION 0x%04X did not take the seed 0x%02X" % (TMPBP_ADDR, TMPBP_SEED))
        return 1

    d.command(CMD_SET_REGISTER, bytes([REG_PC]) + _w(DBG_CODE))
    d.command(CMD_SET_REGISTER, bytes([REG_SP]) + _w(DBG_STACK))

    # NO REACHABLE BREAKPOINT. One temporary breakpoint, at TMPBP_ADDR, which
    # the spin never reaches (W12); the second disabled; no alternate command,
    # no step-over range — so nothing the debugger planted can bring this back.
    payload = (bytes([1]) + _w(TMPBP_ADDR) +
               bytes([0]) + _w(0) +
               bytes([0]) +
               _w(0) + _w(0))

    # A NOTIFICATION FROM BEFORE THE RESUME IS NOT THIS PAUSE'S, AND ON HARDWARE
    # THERE CAN BE ONE. The hardware bench runs the control FIRST on the same
    # machine, and the control hangs up on a debuggee it left running. If this
    # client connects inside the window in which the stub is still dealing with
    # that hang-up, its own CMD_INIT is the byte that wakes the poll: it is
    # answered, and then an NTF_PAUSE follows (issue #48's design for a
    # re-attach). Measured 2026-11-29 on a real Next, build 00.F1: that NTF lands
    # between CMD_INIT's response and CMD_WRITE_MEM's, and was being counted as
    # "early" for the CMD_PAUSE a second later — H7a red three times over a stub
    # whose order was correct. W11's subject is the notification that answers
    # THIS resume, so anything collected before it is set aside, and said so.
    # The jnext bench runs its control on a separate machine, so there this is 0.
    if d.notifications:
        print("NOTE %d notification(s) arrived before CMD_CONTINUE: the attach woke a "
              "debuggee left running; not judged" % len(d.notifications))
        d.notifications.clear()
    d.command(CMD_CONTINUE, payload)

    # W10 asserts this line. The fixture's shape is the whole precondition
    # there, and "the env var was set" is not evidence that it was honoured.
    print("FIXTURE %d bytes, copper=%s"
          % (len(FIXTURE), "no" if NO_COPPER else "yes"))

    print("RUNNING free at 0x%04X, its one breakpoint unreachable; letting it run %.1fs"
          % (DBG_CODE, RUN_SECONDS))
    sys.stdout.flush()
    time.sleep(RUN_SECONDS)

    if WAKE_INIT:
        rc = wake_with_init(d)
        if rc == 0 and WAKE_LOOPBACK:
            rc = wake_with_loopback(d, payload)
        return rc

    if NO_PAUSE:
        print("CONTROL no CMD_PAUSE sent; waiting for a notification that must not come")
        try:
            d.wait_notification()
        except Timeout:
            print("RESULT pause OK control: nothing came back with no CMD_PAUSE sent")
        else:
            print("RESULT pause BAD control: a notification arrived with no CMD_PAUSE sent")
        return 0

    # ONE CALL, AND IT IS ORDER-INDEPENDENT BY CONSTRUCTION. Dzrp.command reads
    # frames until it sees the response carrying this command's sequence number,
    # collecting any notification it meets on the way — so W8 is judged whichever
    # order the stub uses, and W11 judges the order separately from what was
    # collected. A client that insisted on one order would deadlock against a
    # remote doing the other and report a hang instead of the fault.
    problems = []
    try:
        body = d.command(CMD_PAUSE)
    except Timeout:
        print("RESULT pause BAD no response to CMD_PAUSE within %.0fs: the running "
              "debuggee was not stopped" % TIMEOUT)
        return 0
    early = bool(d.notifications)
    if body:
        problems.append("CMD_PAUSE answered with a %d-byte payload, expected none" % len(body))

    try:
        ntf = d.wait_notification()
    except Timeout:
        ntf = None

    if ntf is None:
        print("RESULT pause BAD CMD_PAUSE was answered but no NTF_PAUSE arrived: "
              "the running debuggee was not stopped")
        return 0
    if len(ntf) < 6 or ntf[0] != NTF_PAUSE:
        print("RESULT pause BAD notification is %d bytes, id %d, not an NTF_PAUSE"
              % (len(ntf), ntf[0] if ntf else -1))
        return 0

    reason = ntf[1]
    bp_addr = int.from_bytes(ntf[2:4], "little")

    # W11. Reported before the rest so it is judged even if W8 then goes red.
    if early:
        print("RESULT order BAD the NTF_PAUSE arrived before the CMD_PAUSE response")
    else:
        print("RESULT order OK the CMD_PAUSE response arrived before the NTF_PAUSE")

    # DIAGNOSTIC, not a verdict: which branch of save_nmi_return_address was
    # ENTITLED to run. NR 0xC0 bit 3 is the stackless-NMI enable, so with it set
    # the PC checked below can only have come from NR 0xC2/0xC3.
    #
    # NR 0xC2/0xC3 ARE PRINTED AND MUST NOT BE JUDGED, and that trap is worth
    # naming because it cost this check a day. By the time anything can ask, the
    # poll has fired many times against the STOPPED debugger and every
    # acknowledge overwrites the pair (zxnext.vhd:2054-2070 latches it on any
    # NMI, from any source). So what is read here is a DEBUGGER address, always,
    # on a perfectly healthy stub. The only readable trace of what the latch held
    # at the break is backup.pc, which is what CMD_GET_REGISTERS returns.
    try:
        c0 = d.command(CMD_GET_TBBLUE_REG, bytes([0xC0]))[0]
        c2 = d.command(CMD_GET_TBBLUE_REG, bytes([0xC2]))[0]
        c3 = d.command(CMD_GET_TBBLUE_REG, bytes([0xC3]))[0]
        print("STATE NR 0xC0=0x%02X (stackless %s); NR 0xC3C2=0x%02X%02X is the "
              "LAST poll's, not the break's" % (c0, "on" if c0 & 0x08 else "OFF", c3, c2))
        stackless = bool(c0 & 0x08)
    except Exception as exc:
        print("STATE could not be read: %s" % exc)
        stackless = None

    if reason != BREAK_MANUAL:
        problems.append("break reason %d, expected %d (MANUAL_BREAK)" % (reason, BREAK_MANUAL))

    # A manual break has no breakpoint, so mf_nmi_button_pressed passes zero
    # (`ld hl,0` before its send_ntf_pause, src/mf.asm). A remote that put something else there would be telling
    # the client a breakpoint stopped the program when none did.
    if bp_addr != 0:
        problems.append("the notification named breakpoint 0x%04X where a manual break has none"
                        % bp_addr)

    # THE VERDICT. backup.pc on this path is save_nmi_return_address's and
    # nothing else's — the only other writer needs an RST 0 from a breakpoint,
    # and none was planted. SP is checked with it because the stackless NMI must
    # not have pushed anything onto the debuggee's stack; a non-stackless entry
    # that was mis-accounted would show up here as SP two bytes low.
    try:
        regs = d.command(CMD_GET_REGISTERS)
    except (Timeout, OSError) as exc:
        problems.append("CMD_GET_REGISTERS after the break failed (%s)" % type(exc).__name__)
        regs = b""
    if len(regs) >= 4:
        pc = int.from_bytes(regs[0:2], "little")
        sp = int.from_bytes(regs[2:4], "little")
        print("STATE PC=0x%04X SP=0x%04X (spin 0x%04X, stack 0x%04X)"
              % (pc, sp, SPIN, DBG_STACK))
        if pc != SPIN:
            problems.append("stopped at PC 0x%04X, not the spin at 0x%04X" % (pc, SPIN))
        if sp != DBG_STACK:
            problems.append("SP 0x%04X, not the fixture's 0x%04X" % (sp, DBG_STACK))
    elif regs:
        problems.append("CMD_GET_REGISTERS returned %d bytes" % len(regs))

    # W12. The unreached temporary breakpoint: gone, or still an RST 0?
    try:
        now = d.command(CMD_READ_MEM, b"\x00" + _w(TMPBP_ADDR) + _w(1))
    except (Timeout, OSError) as exc:
        print("RESULT tmpbp BAD 0x%04X could not be read after the break (%s)"
              % (TMPBP_ADDR, type(exc).__name__))
    else:
        if now == bytes([TMPBP_SEED]):
            print("RESULT tmpbp OK the unreached temporary breakpoint at 0x%04X was "
                  "taken out" % TMPBP_ADDR)
        elif now == bytes([BP_OPCODE]):
            print("RESULT tmpbp BAD 0x%04X still holds the step's RST 0 after the "
                  "break" % TMPBP_ADDR)
        else:
            print("RESULT tmpbp BAD 0x%04X reads %s, neither the seed nor an RST 0"
                  % (TMPBP_ADDR, now.hex()))

    # Still serving? An exchange AFTER the break, which is what says the stub
    # came back into cmd_loop rather than merely having emitted a notification.
    try:
        d.command(CMD_READ_MEM, b"\x00" + _w(DBG_CODE) + _w(2))
    except (Timeout, OSError) as exc:
        problems.append("the stub stopped serving after the break (%s)" % type(exc).__name__)

    # The join can exceed the ~20-word verdict budget, deliberately and for
    # C10's and C11's reason: these are INDEPENDENT faults — a wrong PC, a
    # corrupted SP, a break reason that is not MANUAL_BREAK, a breakpoint
    # address a manual break cannot have — and a badly broken asynchronous
    # break is exactly the thing that fails on several axes at once. Each
    # single-cause detail above is inside the budget.
    if problems:
        print("RESULT pause BAD %s" % "; ".join(problems))
    else:
        print("RESULT pause OK stopped the spin at 0x%04X, %s NMI, still serving"
              % (SPIN, "stackless" if stackless else "stacked"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
