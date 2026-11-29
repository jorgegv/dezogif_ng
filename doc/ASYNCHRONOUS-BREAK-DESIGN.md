# Asynchronous break — feasibility and design

**Issue [#22](https://github.com/jorgegv/dezogif_ng/issues/22), milestone M2.** Written 2026-08-08,
before any M2 code existed, to answer one question the plan parked and one it did not think to ask.
**Built 2026-08-10, and the build changed the shape of the thing** — see the next section, which is
the one to read first. **Then read §0.1: on 2026-08-15 the ownership decision moved BACK, and §0's
headline is half superseded.** **And §0.2: on 2026-11-29 the order of the two replies to a Pause was
reversed (issue #48), so every "notification first" below describes the builds before that.** Everything below is the pre-build evaluation, annotated where the
build falsified it and left standing where it did not, because this project annotates superseded
claims rather than editing evidence.

---

## 0. AS BUILT, 2026-08-10 — and the decision that reshaped it

**THE DEBUGGED PROGRAM INSTALLS THE COPPER LIST, NOT THE DEBUGGER** (user's call, before any code).
***HALF SUPERSEDED 2026-08-15 — READ §0.1.*** *The debugger installs one too, at `cmd_init` and
nowhere else, so an ordinary program needs no source change at all. What survives verbatim is the
route for a **Copper-using** program, which is still the only one available to it and still exactly
these two instructions. Everything below stands as the record of the decision it was.*
That single decision removes this document's headline cost. §3.1's argument — that enabling
asynchronous break **destroys** the debuggee's Copper program irrecoverably, because the list is
write-only and cannot be saved — was correct and is now **moot**: the debugger installs nothing, so
there is nothing to destroy. A developer who wants PC-initiated break puts

```
WAIT line,0
MOVE $02,$08
```

at the start of their program, or into their own Copper list, and compiles it out for release.
Measured cost in the program: **44 bytes** (16 for the NR 0x06 bit-3 read-modify-write, 28 for seven
`nextreg` writes; 28 if you trust NextZXOS to have left the gate set, which it does).

**The cost, stated in the direction it now falls:** ~~a program that does not cooperate gets no
asynchronous break at all, and the debugger cannot install one for it — because it cannot read what
it would be overwriting.~~ **RETRACTED 2026-08-15, §0.1: the debugger installs one on a first
`cmd_init`, before there is anything to overwrite. It remains true that it cannot install one for a
program that has ALREADY run and may own the Copper, which is what the guard there refuses to do.** That is a strictly smaller price than the one this document was written to
weigh, and it is why the feature no longer needs to be "opt-in" in the debugger at all: it is opt-in
in the *debuggee*, by construction.

### What the stub gained

`nmi66h` serves a software Multiface NMI (NR 0x02 bit 3). The path is deliberately not the button
path: it never changes the clock unless it breaks in, never reaches `init_main_bank`, and **restores
MMU slot 7**, because it fires while the *debuggee* is executing. The decision itself lives in
`mf_nmi_poll` in the debugger's own bank, behind a two-byte magic check, so that MF ROM bytes — which
cost 32 each, a 16-byte `ALIGN` step in that half plus 16 of the other — are spent only where they
must be. §4.5's byte arithmetic held: the half went 0x140 → 0x170, three steps.

**T4 was NOT inverted, and this document, `CLAUDE.md` and the plan all said it would be.** That
instruction assumed the fix would make a software cause *take over*. It does not: the poll accepts
the cause and then declines unless our image is in `MAIN_BANK` **and** a debuggee is running. In
T4's run no debugger has ever been started, so the decline — and T4's verdict — are unchanged. What
changed is the reason. §4.1 and the plan's risk table are annotated accordingly.

**A defect M2 would have made dangerous was fixed with it.** `nmi66h`'s cause check selected NR 0x02
*before* the instruction that claimed to save the debuggee's NextREG select latch, so what was saved
was always `REG_RESET` — issue #37's second discovery, harmless once per button press and a
recurring corruption of the debuggee at 50 Hz. The latch is now read once at the top of `nmi66h` and
restored on every path that returns to the interrupted code. It costs four bytes **less** than the
version it replaces.

### The poll's costs, in one place

1. **~1288 T-states per frame** — 0.230% at 28 MHz, **1.84% at 3.5 MHz**. Measured; §5.
2. **A spurious break on any byte the module says**, including its own unsolicited
   `<id>,CONNECT` / `<id>,CLOSED` lines. Decided; below.
3. **AN EXTINGUISHED DIAGNOSTIC, and it is not the same thing as (2).** `transport_poll_traffic`
   reads the UART status register, which clears the **sticky** RX overflow and framing bits
   (`serial/uart.vhd:530-539`, cleared on the falling edge of a read of 0x133B). `mf_nmi_poll` asks
   `prgm_state` first, which keeps that away from a *race* with the debugger's own reads — but it
   does not stop the poll wiping an overflow that happened while the debuggee was **running**, ~50
   times a second, before anything can report it. So `Last Error: RX Buffer overflow` will in
   practice never be seen for an overflow during a free run.

   **A lost diagnostic, not a lost guarantee.** The bytes are already gone by the time the flag is
   set, and their loss still surfaces as a DZRP desynchronisation or a timeout, exactly as it would
   have. What is lost is being told which fault it was. Nothing covers it and no run stages it.
4. ~~**The debuggee must carry the two Copper instructions**, or it gets no asynchronous break at
   all.~~ **RETRACTED 2026-08-15, §0.1**: the debugger installs a list at `cmd_init`, so an ordinary
   program carries nothing. It is still true of a program that installs a Copper list **of its own**,
   which overwrites the debugger's — and that program's failure is now *silent where it used to be
   expected*, which is a new cost and is HOWTO state 4.
5. **A WAKE THAT IS NOT A COMMAND LOSES THE `NTF_PAUSE` — and the session** (added 2026-11-29, issue
   #48). Since #48 the poll path receives and runs the command that woke it *before* it notifies
   (§0.2). When what woke it was one of (2)'s unsolicited lines, there is no command: the receive
   times out and reaches `drain_main`, then `main`, which resets the session — and no `NTF_PAUSE` is
   sent at all. **Before #48 the session was lost the same way**, by `cmd_loop` timing out on the
   same line; the difference is only that a notification went out first, to a client that was about
   to lose its session anyway. Reasoned from the code; no run stages an unsolicited line while a
   debuggee runs.
6. **A `CMD_PAUSE` sent while the poll is NOT running gets no response at all** (added 2026-11-29,
   issue #48). With the PC break off — the "C" key, or a serial build not on joy port 2 — nothing
   reads the link while the debuggee has the machine. If the program later stops on a breakpoint or
   an M1 press, the entry path **drains** the link and the command is discarded unread. So the
   client's Pause times out. **Documented, not fixed**: answering it would need something reading
   the link while the debuggee runs, which is exactly the poll that is switched off. See
   `cmd_pause` in `src/commands.asm` and the HOWTO's "When it will not work".

### §4.3's open question is decided: BREAK ON ANY BYTE

`transport_poll_traffic` is O(1) by contract and may not scan, so it cannot tell a `CMD_PAUSE` from
one of the ESP module's unsolicited `<id>,CONNECT` / `<id>,CLOSED` lines. Such a line therefore
breaks a running debuggee in when nobody asked. The alternative — parsing inside the NMI — costs up
to ~100 ms per frame, which is not a poll. The precedent is `cmd_loop`'s own `transport_wait_rx`,
which has always ended on any byte from the module.

**The break reason is `MANUAL_BREAK`**, and no fourth reason was invented: `BREAK_REASON` has three
values (`src/breakpoints.asm:18-20`), DZRP defines no "the client asked", and DeZog's `cspect`
remote already understands the one a button press reports. `cmd_pause` is unchanged, and issue #8's
two prohibitions still hold for #8's own reasons — the break is caused by the **poll**, so by the
time `cmd_loop` reads command 7 the machine is already stopped and `send_ntf_pause` has already set
`prgm_state`.

*(**ANNOTATED 2026-11-29, issue #48: the conclusion holds and the mechanism moved.** The command is
no longer read by `cmd_loop` after the notification; the break path reads and runs it itself, through
`cmd_one`, and notifies afterwards (§0.2). It is still read only once the machine is stopped —
`mf_nmi_button_pressed` sets `PRGM_STOPPED` before it runs the command, as of `b23d418` — so #8's two
prohibitions still hold, and the notification is still sent by the path that knows a transition
happened, not by `cmd_pause`.)*

### TWO THINGS WERE RECORDED HERE AS MEASURED AND UNRESOLVED. BOTH WERE WRONG, AND HOW THEY WERE WRONG IS WORTH MORE THAN EITHER

They are kept, struck, rather than deleted: this section was the handover a reader would have acted
on, and both were confident, specific, and reproduced. Neither was a defect in the Next, in
upstream's handler, or in this stub. Settled 2026-08-11; MEMORY.md carries the runs.

**1. ~~THE REPORTED PC IS WRONG, AND BENCH CHECK W8 IS A STANDING RED BECAUSE OF IT.~~ THE CHECK WAS
READING THE WRONG FIELD.** The run was described correctly — the notification arrives, carries
`MANUAL_BREAK`, the command is answered, the stub serves on, the control is silent — and the
conclusion drawn from `0x0000` was not. `NTF_PAUSE`'s payload is
`[id][reason][bp_addr_lo][bp_addr_hi][bank+1][string]` (`src/message.asm:342-362`), and `bp_addr` is
the address of the **breakpoint** that stopped the program. `mf_nmi_button_pressed` passes
`ld hl,0` (`src/mf.asm:169`) because a manual break has no breakpoint. So those two bytes are
`0x0000` by design, on every remote, for every asynchronous break — and the 2026-08-05 hardware
capture of a real M1 press in this repository records exactly that (`payload=01 01 00 00 00 00`,
with the PC arriving separately as `CMD_GET_REGISTERS` → `0x801C`). The `0x0000` was an honest
reading of a field that is not the PC.

**Measured, on the same run that reported the red**: `CMD_GET_REGISTERS` returns **PC `0x802D`,
SP `0x9F00`** — the fixture's spin and the fixture's own stack. And `save_nmi_return_address` took
its **stackless** branch (NR `0xC0` = `0x0A`), so the PC came out of NR `0xC2`/`0xC3`. That closes
MEMORY.md 2026-08-05's standing gap: *which* branch of that routine runs had never been
distinguished anywhere, and now is, in the emulator.

**The trap that produced the wrong diagnosis is still there and is now named in the check**: NR
`0xC2`/`0xC3` read back *after* a break always hold a **debugger** address, because the poll keeps
firing against the stopped debugger and every acknowledge overwrites the pair. That is not evidence
about what the latch held at the break, and it reads exactly like evidence.

**2. ~~A SOFTWARE NMI DOES NOT RELIABLY RETURN TO THE INSTRUCTION IT INTERRUPTED.~~ IT DOES. THE
DERAIL WAS AN ARTEFACT OF `--inject`.** jnext's `Emulator::inject_binary`
(`src/core/emulator.cpp:6683-6726`) sets PC, SP and IFF1/IFF2 and **never clears the CPU's HALTED
flag**. NextZXOS idles in a `halt`, so an injected program inherits `halted = 1`; running DI'd it
can never clear it, because FUSE clears that flag only in an interrupt or NMI acknowledge. The
**first** NMI then takes jnext's `z80.halted ? pc + 1 : pc` branch
(`src/cpu/z80_cpu.cpp:636`) and captures the interrupted PC **plus one**.

So exactly one return — the first — landed a byte late, and eight NOPs either side were simply wide
enough to absorb it. The "18132 iterations across ~400 NMIs untouched" was not the padding
suppressing a recurring fault; it was the program surviving a single one-off.

**Proved by removal**, on `main`'s own ROM, one three-byte prologue apart and nothing else changed:
with `ei : halt : di` (one maskable interrupt clears the flag) a `jr $` under this Copper list is
returned to **402 times out of 402**; without it, the same loop derails on its first NMI and the
latch reads `0x9001` for an interrupted PC of `0x9000`. The **stackless enable makes no difference**
— with NR `0xC0` bit 3 cleared, so that the NMI pushes onto the program's own stack, the derail is
byte-identical, which is what rules the stackless machinery out rather than arguing it out.
T9's fixture carries the prologue and no padding. The `--inject` defect is jnext's and is written up
for filing; nothing here depends on it being fixed.

### A LIMITATION NOBODY HAD WRITTEN DOWN, AND IT ANSWERS THE PLAN'S OPEN QUESTION 5

**Any live DivMMC automap session blocks every Multiface NMI, the poll included, for its whole
duration.** `zxnext.vhd:2107` accepts one only `if nmi_assert_mf = '1' and port_e3_reg(7) = '0' and
divmmc_nmi_hold = '0'`, and `divmmc_nmi_hold` is DivMMC's `o_disable_nmi <= automap or button_nmi`
(`device/divmmc.vhd:150`), where `automap` is asserted for the whole time `automap_held = '1'`
(`:148`). That is not merely the esxDOS NMI menu: it is **any** esxDOS file-I/O call, any dot
command, any `RST 8` trap window. The same gate applies while CONMEM is held (`port_e3_reg(7)`,
`:4181`), which is `.mfinstall`'s config-mode window.

Requests are dropped rather than queued (`:2095-2116`), so each lost poll simply retries next frame
— but **a debuggee sitting inside a long esxDOS call cannot be paused until it comes out**, and
nothing in software can see this happen, because `nmi_mf` never latches and `nmi66h` never runs.

The mirror case: a DivMMC (drive) button press landing while our handler executes is dropped, since
`nmi_assert_divmmc` is accepted only `and mf_is_active = '0'` (`:2109`). Our handler is short, so the
exposure is small — but it is per frame.

**Memory state is not at risk in either direction**, and that was checked rather than assumed: while
`mf_mem_en = '1'` the priority arbiter sets `sram_pre_override <= "000"` so DivMMC automap cannot
newly trigger (`:3029-3036`, `:3137`), a pre-existing `automap_held` self-holds unchanged, and
`divmmc_retn_seen <= z80_retn_seen_28 and not mf_is_active` (`:4111`) means our own exit RETN is
deliberately not seen by DivMMC as its own.

**None of this has been observed running.** It is read from the VHDL, and no run anywhere stages a
poll landing inside a DivMMC automap window.

### 0.1 AS BUILT AGAIN, 2026-08-15 — the DEBUGGER installs a list, at `cmd_init` and nowhere else

**Maziac's idea, and it costs an ordinary program nothing at all: no source change, no 44 bytes, no
raster line to pick.** §0's decision is therefore half retracted — not because its reasoning was
wrong, but because it answered a question nobody had asked precisely enough. It weighed *"may the
debugger install a list?"* as though the answer could not depend on **when**.

**THE PREMISE IS ONE PROPERTY OF THE HARDWARE, AND IT IS WHAT MAKES THIS LEGAL.** The Copper has its
own instruction memory and **keeps executing after the CPU program that wrote the list has gone.**
So a list can be written *before the debuggee exists*, and still be running once it does. Nothing in
§3.1 contemplated that, because §0's framing put the write at resume time, where the debuggee's own
list is already live.

**A *FIRST* `cmd_init` IS THE ONLY SAFE MOMENT AND THAT IS THE WHOLE DESIGN.** It runs as a DZRP
client opens a session — before `CMD_WRITE_BANK` has pushed a single bank, and long before anything
runs. There is provably nothing there to destroy. So the debugger writes a list at exactly the one
instant at which §3.1's irrecoverable cost is zero.

**"A FIRST" IS LOAD-BEARING AND THE FIRST VERSION OF THIS SECTION SAID ONLY "`cmd_init`", WHICH WAS
WRONG — found in review before it shipped.** A *re-attach* also reaches `cmd_init`, and by then a
debuggee may own the Copper. The path is ordinary rather than exotic, which is what makes it worth
the paragraph: a debuggee resumed with `CMD_CONTINUE` and no temporary breakpoint is this feature's
own headline use case; its client can then be lost with no `CMD_CLOSE` — `KNOWN-ISSUES.md` #18 and
#19, and nothing detects that while a debuggee is genuinely `PRGM_RUNNING`; a new client connects and
its `CMD_INIT` is the first byte the poll sees, so the poll breaks in and `cmd_call` — which
dispatches on the command byte and carries no `prgm_state` guard of its own — hands it to `cmd_init`.
Unguarded, that reconnect overwrites the debuggee's own live list, irrecoverably.

So `copper_break_arm` installs only while **`prgm_state` is `PRGM_IDLE`**, which is exact for the
question: that value holds only while nothing is loaded, running or stopped. **The call in `cmd_init`
sits ABOVE the `PRGM_LOADING` write it used to sit below, and that ordering is the whole safety of
it** — below, the guard reads `PRGM_LOADING` every time and is **silently inert**. It is stated at
both sites for that reason.

**Refusing loses no break**: the list installed on the first attach is still running unless the
debuggee replaced it, and the "C" key forces an install.

**WHAT IT DELIBERATELY DOES NOT GUARD, AND THE FIRST VERSION OF THIS PARAGRAPH NAMED ONE ROUTE WHERE
THERE ARE FIVE.** Nothing stops the Copper when a session ends, so a later `CMD_INIT` installs over
whatever the previous program left running. `main`'s prologue is what writes `PRGM_IDLE`, and it is
entered from `cmd_close` **and from `drain_main`'s four callers** — `cmd_not_supported`,
`error_payload_too_big`, `error_write_main_bank`, and `rx_timeout`/`rxtx_error` in **both**
transports. Only the first is "the client has said the session is over"; an RX timeout is the stub
deciding so after a network hiccup. Enumerated in review.

**It is accepted for all five, by one argument rather than five.** `main`'s prologue says in its own
comment that coming there means *"there is no session to preserve"*, and it acts on that: it resets
`backup.speed`, `backup.interrupt_state`, `backup.layer_2_port` and `slot_backup.slot0`. So by the
time `PRGM_IDLE` is readable the debuggee **cannot be correctly resumed whatever we do about the
Copper**, and destroying its list is a consequence of a loss that has already happened rather than a
new one. Nothing stages it.

**And that is also why the obvious structural close is wrong.** Calling `copper_break_stop` from
`main`'s prologue would make "`PRGM_IDLE` implies no live Copper" a real invariant — and would stop a
Copper-using debuggee's raster effects on **every** RX timeout, including the ones after which
nobody re-attaches and nothing else was lost. Strictly worse, and three bytes out of nine.

**The guard's check is `ut_utilities.UT_copper_break_arm_refuses_re_attach`, headless, on the
dangerous direction** — inert guard means it installs when it must not — with **W10** covering the
other direction end to end. Shown red by removing the three guard instructions, and the red is
double: the case reports `UT-FAIL`, **and it takes the whole suite down**, 5 of 71 cases run with no
`UT-DONE`, because the install left a Copper list raising a Multiface NMI 50 times a second and the
image's stock Multiface ROM took the machine. That is measured, and it is also why the install
direction is not asserted from inside a unit test.

**IT MUST NOT BE CALLED FROM A RESUME OR FROM A BREAK, and that is the constraint §3.1 now serves
rather than the prohibition it used to be.** By then a debuggee's own list may be live, and
re-installing would destroy it on **every** `CMD_CONTINUE` — taking §3.1's escape hatch away from
precisely the programs it was written for. The write-only finding is untouched, cited in
`ui.asm`'s `copper_break_arm`, and is exactly why there is one call site and it is where it is.

**What each half of §0 becomes:**

| §0 said | now |
|---|---|
| the debugger installs nothing | it installs one, at `cmd_init` |
| a program that does not cooperate gets no break at all | **retracted** — an ordinary program gets it free |
| a Copper-using program carries the two instructions itself | **unchanged, and still the only route it has** |
| opt-in in the *debuggee*, by construction | opt-**out** in the *debugger*, by the **"C" key** |

**THE "C" KEY IS AN OFF SWITCH AND NOT A SETTING, WHICH IS WORTH STATING BECAUSE ITS "OFF" IS
BLUNTER THAN IT LOOKS.** It exists for two reasons: the poll costs ~1288 T-states a frame (§5), 1.84%
of a frame at 3.5 MHz, which a contended-memory or beeper program may not want to pay; and a program
that owns the Copper may simply want the debugger's hands off it. What "off" *does* is stop the
Copper — because the list cannot be read, it cannot be edited, so there is no way to remove two
instructions from it. **It therefore stops a debuggee's own list too, if the debuggee installed
one.** That is the honest cost of the key, and it is why the key exists rather than the feature being
unconditional.

**THE CHECK IS W10, AND ITS FIXTURE IS THREE BYTES.** `di : jr $`, installing nothing — no NR `0x06`
gate, no list. So the only thing that can raise a Multiface NMI 50 times a second is the list
`cmd_init` armed, and a break there is that list and nothing else. **W8 cannot see this feature at
all**: its fixture arms the Copper itself, so it is green either way. Shown red the decisive way, one
ROM apart with the same fixture and the same client — against `main`'s ROM the client reports *"no
response to `CMD_PAUSE` within 25s"*.

**W10 needs its own emulator run, and that is not tidiness**: the Copper outlives the program that
wrote the list, which is this feature's whole premise, so a W10 sharing a machine with W8 would break
in off *W8's fixture's* list and pass for the wrong reason.

**Cost: +132 bytes in BOTH ROMs** — 41 for the mechanism, 6 for the first-attach guard, the rest for
the "C" key and its screen row. **WiFi headroom 141 → 9 bytes**, which closes that build; taken with
that known. *(**Reopened 2026-11-29: 167**, measured, after the 200-byte debug stack moved out of
the image — §0.2 and `CLAUDE.md`'s headroom paragraph.)*
Row **14** was the one free row on both screens, and the benches that read this screen as text read
rows 7, 8 and 12, so nothing they look at moved.

**AND THE SERIAL BUILD GETS THIS TOO, WHICH IS COVERED BY `J6` RATHER THAN BY AN ARGUMENT.**
`cmd_init`'s call to `copper_break_arm` is common code with **no `ROM_VARIANT` guard**, so
install-on-first-attach applies identically to the UART build — and since the joy-port default is 2,
**the serial ROM ships with PC-initiated break on**. `make test-uart-break`'s run 4 is W10's
argument on that transport: the same fixture minus its 44 bytes of Copper setup, broken in over the
cable by the list `cmd_init` armed. **Shown red against `main`'s UART ROM with J1 green in the same
run** — J1 cannot see this feature, because its own fixture arms the Copper. Found by the reviewer
as a coverage gap that would otherwise have shipped as a documented one.

**NOT COVERED.** **Hardware** — nothing in this change has been near a Next; Maziac's confirmation of
2026-08-15 covers the pre-existing UART break, not this. **A program that installs its own list
WITHOUT the two instructions** now replaces a working break with a non-working one **silently**,
where before the break simply never existed and its absence was expected — a real new cost, staged by
no run, and written into the HOWTO as state 4. And **`copper_break_stop` stopping a debuggee's list**,
above, which nothing exercises either.

### 0.2 AS BUILT AGAIN, 2026-11-29 — the response first, then the notification (issue #48)

**THE STUB HAD THE ORDER BACKWARDS AND HARDWARE HAD NOT MINDED.** DZRP 2.2's `CMD_PAUSE`: *"If a
program is stopped a NTF_PAUSE notification is sent as well. The notification must be sent AFTER the
CMD_PAUSE response."* As built in §0 the poll path did not drain the link, sent the `NTF_PAUSE`, and
fell into `cmd_loop`, which then read and answered the pending `CMD_PAUSE`: notification first. DeZog
3.7's `cspect` remote tolerated that on a real Next on 2026-08-11 (§6), which is a fact about that
client and stays true. A client that waits for its response before it expects a notification would
see an unexpected frame first, or time out.

**What the poll path does now.** After the entry path has saved the machine, stopped, and taken the
step's temporary breakpoints back out (issue #45), it receives and runs **one** command —
`cmd_one`, `cmd_loop`'s body factored out — and only then sends `NTF_PAUSE` and enters `cmd_loop`.
That command is whichever woke it, which is `CMD_PAUSE` when a client clicked Pause. **A button press
is unchanged**: nobody asked, the link was drained, and it notifies at once.

**`prgm_state` goes to `PRGM_STOPPED` before the command runs, and before `nmi_return` re-arms the
NMI**, because a whole command now runs with the Copper still firing, and `mf_nmi_poll`'s first
question is whether a debuggee is `PRGM_RUNNING`: left so, the next frame's poll would see the
command's own bytes and break into the debugger. *(As of `b23d418`. A defect in this ordering was
found in review — a re-attaching client's `CMD_INIT`, as the waking command, has its `PRGM_LOADING`
overwritten — and was being fixed when this was written. This section does not describe that fix.)*

**Generic, not special-cased to command 7**, and that was a decision. Parsing for `CMD_PAUSE` would
cost bytes and be wrong for the other commands that can wake a running debuggee: a reconnecting
client's `CMD_INIT` is answered and *then* told the machine is stopped.

**What it gives up, stated rather than discovered.** A command that does not return to its caller
takes the notification with it: `CMD_CONTINUE` resumes (nothing to report), `CMD_CLOSE` ends the
session, and `CMD_LOOPBACK` leaves through `main_loop.continue`, so a client looping back at a running
program gets its echo and no `NTF_PAUSE`. A wake that is no command at all loses the notification and
the session (§0, cost 5). And a `CMD_PAUSE` sent while the poll is not running gets no answer (cost
6).

**AND THE `CMD_LOOPBACK` CASE ALSO LEFT `main_loop` RUNNING ON A SKEWED STACK, found in review and
fixed the same day.** The poll path runs the waking command through `cmd_one_ended`, so a handler
has two return addresses above it where `cmd_loop` gave it one. `cmd_loopback` leaves by `pop af` /
`jp main_loop.continue`, which drops one, so `main_loop` ran two bytes high: its `pop de` took the
`.notify` return address as the border-timer count and its `pop bc` read the word at
`debug_stack.top`. Every later turn pushed that word back. **A break by any route had the same shape
four bytes wide**, and that part is upstream's: a break enters `cmd_loop` at `debug_stack.top` with
no `main_loop` frame at all. Since the stack move, what sits above `debug_stack.top` is dead space
in `MAIN_BANK`. So the damage was a wrong border cadence and stray writes there, never the debugger's
own data.

**The fix is `main_loop.continue` setting SP to `debug_stack.top-4` itself** — the only place
`main_loop`'s frame ever sits, since every other way in is `main_idle` at `debug_stack.top`. So on
the idle path it pops exactly the words `main_loop` pushed, and `CMD_LOOPBACK` behaves as before.
It is in `main.asm` and not in `cmd_loopback`, so the `pop af` and the unit tests' `ret` stub of that
label are unchanged. +5 bytes in both ROMs. **Bench check W14** rides on W13's run. It resumes the
debuggee, wakes it with a `CMD_LOOPBACK`, idles, and requires four seeded bytes above
`debug_stack.top` to be untouched. Red first, against `7c59582`'s ROM: *"main_loop wrote above
debug_stack.top: a55ac33c became a25ac33c"*. The seed's low byte is the border timer's C, counted
down three times, which is exactly the mechanism above. The break-path variant is not staged; the same instruction fixes
it, and that half rests on reading the code.

**Rejected.**
- **Upstream's own approach, sending `NTF_PAUSE` from `cmd_pause`.** Upstream (`maziac/dezogif`,
  checked at `71c7ad0`) answers and then calls `send_ntf_pause` unconditionally, which also writes
  `PRGM_STOPPED`. That gets the order right on a poll break and is wrong everywhere else: from
  `cmd_loop` the machine was already stopped, so it reports a transition that did not happen and
  clobbers `PRGM_LOADING` — exactly the two things issue #8 forbids, and C12's case. The break path is
  where a transition is known to have happened, so the notification belongs there.
- **A special case for command 7** (above): bytes, and wrong for `CMD_INIT`.

**The check is W11**, on W8's run: the client observes which of the two arrived first.
**NOT COVERED**: hardware — nothing in this change has run on a Next, and **DeZog has not driven the
new order**; the 2026-08-11 run is of the old one. And the `CMD_LOOPBACK` and non-command cases above,
which no run stages. *(The `CMD_LOOPBACK` case's stack is staged by W14 since review; that it sends
no `NTF_PAUSE` is printed by the client and not judged.)*

---

**Verdict (2026-08-08, before the build): it can be done, and it should be OPT-IN rather than
default.** The mechanism works and is already proven headless. What the plan understates is the
price: enabling asynchronous break **destroys** any Copper program the debuggee had, irrecoverably,
and the debuggee can switch the break off by accident in a way nothing can recover from without a
human pressing the M1 button.

*(**ANNOTATED 2026-08-10**: the destruction half is moot as built — §0. "Opt-in" survives in a
different and better form: it is opt-in in the debuggee, which is where the two instructions live.)*

Everything below about hardware is read from the FPGA VHDL with line citations, per this project's
first hard rule. Everything about the stub is read from `src/`. Where something is an estimate or a
design opinion it says so.

---

## User story — a Pause click, end to end

*(**ANNOTATED: built 2026-08-10 (§0), and the order of steps 10 and 11 was reversed on 2026-11-29
(§0.2).** The walkthrough is left as the pre-build design it was; the annotations at steps 10 and 11
say what ships.)*

**NONE OF THIS HAS BEEN BUILT.** No M2 code exists, so what follows is a walkthrough of the design
in §2-§5, not a description of working code. Read it as *what would happen*. Every step is either
cited to the VHDL or to `src/` — which describe what exists **today**, before M2 touches it — or is
marked as a decision M2 has not made. §6's list of what this document does not establish governs
this section as much as the rest, and two of the twelve steps below are open rather than settled.

### Before anything runs: what opting in costs

The stub installs a two-instruction Copper program (§2, §4.4):

```
WAIT line,N        ; N is the raster line; not fixed anywhere here.
MOVE $02,$08       ; NR 0x02 bit 3 = generate Multiface NMI. T5's fixture uses line 100.
```

**That is destructive, and it is why the feature is opt-in rather than default.** *(**As built it is
not**, because of **when** the stub writes it — `cmd_init`, before the debuggee exists. §0.1. The
destructiveness below is real and is what confines the write to that one moment.)* The Copper's
1024-instruction list is write-only — both instruction RAMs discard their CPU-side read output
(`zxnext.vhd:3959-3976`, `:3980-3998`) and NR `0x60`/`0x63` have no read decode (`:6286-6287`) — so
the debugger cannot save and restore whatever the debuggee had there. Installing this destroys it,
irrecoverably, for the rest of the session. §3.1 has the full argument, including the escape hatch:
a Copper-using program can carry these two instructions in **its own** list instead.

### The walkthrough

1. **The user clicks Pause in VS Code.** DeZog sends `CMD_PAUSE` — command 7 — over TCP to
   `<next-ip>:11000`.

2. **It crosses the WiFi link to the ESP-01**, which emits `+IPD,<id>,<len>:` and the frame on its
   UART TX line.

3. **The bytes land in UART0's Rx FIFO** — *"Both uarts have a 512 byte Rx buffer and a 64 byte Tx
   buffer"* (`serial/uart.vhd:24`). **Nothing is reading them.** The debuggee owns the CPU and
   the debugger is not executing between polls, which is exactly why a byte cannot wake anything by
   itself — §1.

4. **Meanwhile, 50 times a second, the Copper reaches line N and executes `MOVE $02,$08`.**

5. **The FPGA turns that into an NMI.** The write raises `nmi_gen_nr_mf` (`zxnext.vhd:3832`), which
   sets the latch `nr_02_generate_mf_nmi` (`:3840-3851`) and reaches `nmi_assert_mf` — ANDed there
   with **NR `0x06` bit 3** (`:2090`), the gate that catches every Multiface NMI source. Its
   power-on value is `'0'`, but NextZXOS leaves it set (§3.2), so a guest inherits it. The Z80
   samples `/NMI` at an instruction boundary (`cpu/t80n.vhd:1663-1669`, `:1765`).

6. **The NMI is taken, and the return address does not go on the debuggee's stack.** In stackless
   mode it lands in NR `0xC2`/`0xC3` instead — the plan's §3.4, which is where that mechanism is
   documented rather than here. MF ROM pages in at `0x0000` and MF RAM at `0x2000`
   (`zxnext.vhd:3029-3035`), and execution starts at `0x0066`.

7. **`nmi66h` runs — the routine M2 has to change.** Today it reads NR `0x02`, masks `00011100b`
   and returns unless the result is zero: button causes only, which bench **T4** asserts. M2 teaches
   it to accept a software cause and ~~**inverts T4 in the same change**~~ — **it did not need to;
   see §0** (§4.1).

   It also needs a **fast path**, not a widening of the existing one. The current entry runs **82
   instructions** before the dispatch decides anything — saving the NextREG select, reading and
   changing the turbo mode, polling the keyboard for Symbol Shift, comparing six magic bytes.
   Reasonable once per button press; wrong 50 times a second.

8. **Is a debuggee running?** Answered from a flag in **MF RAM**, because the decision has to happen
   *before* `MAIN_BANK` is paged in and so cannot live in the debugger's own bank. MF RAM is
   addressable throughout `nmi66h` and costs no ROM bytes — the same reasoning that put
   `MF.nmi_slot7` there for issue #26 (§4.1).

9. **`MAIN_BANK` is paged into slot 7 and the FIFO is polled.** `transport_byte_available` is O(1)
   in the UART build and, in the ESP build, gates its expensive `+IPD` scan behind the same O(1)
   check (§4.3).

   9a. **Empty — the common case, ~50 times a second.** Clear the NMI cause latch and return. **Two
   traps, both of which have bitten this project already.** NR `0x02`'s bits 1:0 *written* trigger a
   reset (`zxnext.vhd:6370-6371`) while *read* they are reset history (`:1306`, `:1732-1739`), so a
   read-modify-write would reset the machine 50 times a second — upstream's `and 10000000b` mask is
   what prevents it and **must not be lost** (§3.4). And the exit **must restore MMU slot 7**,
   unlike the existing immediate return, which deliberately does not because it only ever runs while
   the debugger itself is executing. Getting that wrong is issue #26 again (§4.2).

   9b. **Non-empty — the Pause has arrived.** The full entry path runs:
   `save_nmi_return_address` reads the PC back out of NR `0xC2`/`0xC3` (`src/mf.asm`), registers are
   saved, and per §4.4 the Copper list is stopped on the way in.

10. **The break is reported.** `send_ntf_pause` (`src/message.asm:325`) sets `prgm_state` to
    `PRGM_STOPPED` and writes `NTF_PAUSE`; VS Code shows the program stopped, with PC and registers.

    *(**AS BUILT SINCE 2026-11-29, this is step 11's second half, not step 10.** The `CMD_PAUSE` is
    answered first and the notification follows — §0.2.)*

11. **What becomes of the `CMD_PAUSE` itself is NOT settled here.** The shape the design implies is
    the one the M1 button path already produces — notification first, then `cmd_loop` reads the
    pending command and answers it with the Length=1 response the specification requires, since
    `mf_nmi_button_pressed` sends the notification and falls straight into `cmd_loop`
    (`src/mf.asm`). **Two things stop that being a settled sequence, and each is M2 work rather than
    a detail:**

    - **The existing break path drains the link immediately before notifying.**
      `mf_nmi_button_pressed` calls `transport_drain` — discard everything until 100 ms of quiet
      (`src/transport_uart.asm:174`) — and then `send_ntf_pause`. That is right for a *button*
      press, where there is no pending command and junk on the link should go. **Reused unchanged
      for an asynchronous break it would discard the very `CMD_PAUSE` that caused the break**, and
      DeZog would block on a response that never comes.
    - **Whether the command is still in the FIFO at all depends on §4.3's open question.** "Break on
      any byte" leaves it there for `cmd_loop` to read normally. "Parse first, break only on a real
      command" has already consumed at least the header inside the NMI handler, so something has to
      carry the partly-read frame across into `cmd_loop`.

    *(**SETTLED, TWICE.** M2 (§0) skipped the drain on a poll break — `MF.nmi_poll_break` — and broke
    on any byte, leaving the command in the FIFO; that built exactly the sequence described above,
    notification first. **Issue #48 (§0.2) reversed it**: DZRP 2.2 requires the response first, so
    the break path now reads and answers the waking command itself and notifies afterwards.)*

12. **The user inspects, sets breakpoints, hits Continue.** `CMD_CONTINUE` resumes as it does from a
    breakpoint today, **plus one thing that is new**: §4.4 puts installing the Copper list on the
    resume path, so it goes back in here — having come out at step 9b.

### What `cmd_pause` has to become

Today `cmd_pause` (`src/commands.asm`) answers with the Length=1 response and does nothing else, and
issue #8 made that deliberate: it is only ever reached from `cmd_loop`, which runs only while the
debugger is stopped; writing `prgm_state` would clobber `PRGM_LOADING` and break the next
`cmd_continue`'s "loading finished" branch; and it sends no `NTF_PAUSE`, because that notification
reports a *transition* and none happens there.

**Asynchronous break overturns none of that, and the reason is worth stating precisely.** The break
is caused by the **poll**, not by the handler. By the time `cmd_loop` reads command 7 the machine is
already stopped and the transition has already been reported by whoever caused it — step 10. So
`cmd_loop` still runs only while stopped, there is still nothing for `cmd_pause` to pause, and both
of #8's prohibitions hold for exactly the reasons #8 gives them.

*(**ANNOTATED 2026-11-29, issue #48.** "The transition has already been reported … step 10" is no
longer the order: the break path answers command 7 through `cmd_one` and reports the transition
afterwards (§0.2). The argument survives — the machine is already stopped when the handler runs, so
there is nothing to pause, and the report still comes from the path that caused the transition, not
from `cmd_pause`.)*

**What M2 must change is the handler's own comment, which asserts the opposite in as many words**:
*"while the debuggee runs nothing polls the link and no command can be received at all"*. That is
true today and is precisely what M2 makes false. Left standing, it would tell the next reader that
the command cannot arrive in the state M2 was built to create.

### What it costs in time

**Arithmetic, not a measurement.** The poll fires once a frame, so the wait from byte-in-FIFO to
break is **up to ~20 ms** — one frame at the 50 Hz this document assumes throughout. On top of that
sits the WiFi round trip, **measured** at a median of 11.2 ms on a real Next
([HARDWARE-TESTING.md](HARDWARE-TESTING.md), H4). So a Pause click should stop the machine in a few
tens of milliseconds. The 11.2 ms is real; the sum is not, and nothing has run.

**The running cost is an estimate nobody has measured**, and §5 says so at length: the plan's
~100-200 T-states/frame (≈0.3%). Two things make a naive figure misleading — part of the entry runs
at the **debuggee's** clock before the handler switches to 28 MHz, and that switch happens 50 times
a second, which is a different kind of perturbation from stolen cycles for anything doing
contended-memory or beeper timing. **M2 measures it rather than inheriting it.**

### Three ways it stops working, and one has no recovery

**The debuggee can switch the break off silently, and nothing can put it back.** Clearing NR `0x06`
bit 3 kills every Multiface NMI source. And a write of NR `0x62` that **changes** the mode bits
restarts our list from index 0 — the guard is `last_state_s /= copper_en_i`, with the pointer reset
sitting inside a further test for a new mode of `"01"` or `"11"` (`device/copper.vhd:69-78`) — while
mode `"00"` stops it outright and a write carrying the **same** mode leaves the pointer alone.
Writing list content through NR `0x60` overwrites ours regardless of the mode. The obvious
mitigation, re-asserting from the poll, **cannot work**: once the Copper stops, the poll is the
thing that would have re-asserted it. Recovery is an M1 press — the button the feature exists to
remove. §3.2.

**A second NMI arriving while the handler runs is dropped, not queued** (`zxnext.vhd:2095-2116`,
`:2164`). Harmless for a periodic poll, since the next frame's fire serves — but the handler's
duration directly reduces the poll rate. §5.

**Config mode suppresses the poll entirely while it is active** (`zxnext.vhd:2102-2105`,
`:2156-2157`), and `.mfinstall` opens that window three times per install. Self-recovering — the Copper
keeps running and the next frame's fire is accepted — so the cost is a poll or two missed, not a
dead break. §5.

### Two decisions still open, and the first of them decides steps above

**What counts as "traffic"?** When the FIFO is non-empty the ESP build may spend up to ~100 ms
synchronising, inside an NMI, with the debuggee stopped. If what arrived was a real command that is
fine — we are about to break anyway. If it was one of the module's unsolicited lines
(`<id>,CONNECT`, `<id>,CLOSED`) it is 100 ms stolen from the debuggee for nothing, or, if the
handler breaks on any traffic rather than parsing, a **spurious break the user did not ask for**.

Break on any byte, or parse first? Both have a visible cost, §4.3 records the decision as unmade,
and it is what settles step 11's second bullet as well as step 9b's shape.

**And nothing has chosen the break reason step 10 reports.** `BREAK_REASON` holds only `NO_REASON`,
`MANUAL_BREAK` and `BREAKPOINT_HIT` (`src/breakpoints.asm:18-20`), so a poll-triggered break would
report `MANUAL_BREAK` and be **indistinguishable from an M1 press to the client** — DZRP offers no
third reason. Whether that is acceptable, or wants one, is unmade.

### Why the design is shaped around a poll rather than a cause

**You cannot tell a Copper-caused NMI from a CPU-caused one — ever.** Both are muxed onto one
untagged bus before `nmi_gen_nr_mf` computes (`zxnext.vhd:4775-4777`), and the latch it feeds is a
single bit; nothing anywhere records a source. That was the plan's open question 5b, and the answer
is that it is unanswerable.

**But a poll-shaped handler does not need to know.** If the contract is *"poll, and break only if
there is traffic"*, a debuggee's own write to NR `0x02` costs exactly one wasted poll that returns
immediately. That reframing is what makes the impossibility stop mattering, and it is why every step
above is built around the poll. §3.3.

---

## 1. What asynchronous break is for

`dezogif`'s headline limitation is that you cannot pause a running program from the PC — you must
walk over and press the M1 button. In WiFi mode the machine is on the network, so the button is the
only thing left that needs a person in the room. M2 removes it: DeZog's Pause sends `CMD_PAUSE`, the
byte lands in UART0's RX FIFO, and *something on the Next has to notice*.

The debugger is not executing while the debuggee runs, so noticing requires an interrupt the
debuggee cannot be relied upon to permit. That is the whole problem, and it is why the answer is an
NMI rather than the UART's own IM2 interrupt.

---

## 2. The mechanism, and why there is no alternative

A two-instruction Copper list — `WAIT line,N` then `MOVE $02,$08` — raises a Multiface NMI at a
chosen raster line, every frame, with **no CPU involvement and no dependence on the debuggee's
interrupt mode**. The handler polls the RX FIFO and returns immediately if there is nothing to do.

**This is the only such mechanism on the machine.** Every candidate was traced to where it lands:

| candidate | where it ends up | usable as a periodic poll? |
|---|---|---|
| Copper `MOVE` to NR `0x02` bit 3 | `nmi_gen_nr_mf` → `nmi_sw_gen_mf` → `nmi_assert_mf` (`zxnext.vhd:3832`, `:3837`, `:2090`) | **yes** |
| M1 button | `hotkey_m1`, from top-level pin `i_SPKEY_FUNCTION(9)` (`zxnext.vhd:6348`, `:69`) | no — manual |
| I/O trap on `0x2FFD`/`0x3FFD` | gated on an actual `iord`/`iowr` cycle (`zxnext.vhd:2723-2725`) | no — fires on a debuggee *access*, not on time |
| UART RX interrupt | `im2_int_req` (`zxnext.vhd:1941-1944`) — the **maskable** INT bus | no — needs the debuggee's IM2 setup |
| **line / raster interrupt** (NR `0x22`/`0x23`) | `line_int_pulse` → `im2_int_req` (`zxnext.vhd:1944`) | **no — never reaches NMI**, checked specifically |
| DMA / CTC interrupt enables | `im2_int_en` / `im2_dma_int_en` only | no |
| expansion-bus NMI | `i_BUS_NMI_n`, a physical pin (`zxnext.vhd:2089`, `:202`) | no — needs external hardware |

`nmi_activated` has exactly three inputs — `nmi_mf`, `nmi_divmmc`, `nmi_expbus` (`zxnext.vhd:2093`)
— and their set conditions are the complete list above (`:2107-2112`). So the Copper is not merely
the *best* option; it is the only one, and a design that finds the Copper cost unacceptable has no
fallback to retreat to.

**It is already proven.** `test/copper_nmi.asm` is bench check **T5**: the list above raises the
Multiface NMI at line 100 under jnext and the stock Multiface monitor takes the screen, 91.41%
repainted. The encoding is read from `device/copper.vhd:91-104`, not from a wiki.

---

## 3. The costs, in descending order of how much they should change the plan

### 3.1 The Copper list is WRITE-ONLY, so the debuggee's program is destroyed, not borrowed

**ANNOTATED 2026-08-10: THIS SECTION'S FACTS ALL HOLD AND ITS CONCLUSION IS MOOT.** The list really
is write-only and really cannot be saved and restored — every citation below stands. What the build
changed is who writes it: the debugged program does, so the debugger destroys nothing and the
"cannot be debugged with asynchronous break enabled" consequence does not arise. The escape hatch at
the end of this section became the primary route. See §0.

**ANNOTATED AGAIN 2026-08-15, and the facts hold a second time while the conclusion moves a second
time (§0.1).** The debugger does install a list now — **at `cmd_init`, and nowhere else**. That is
not a weakening of this section, it is this section applied: because the list can never be given
back, the only defensible moment to write one is the one at which there is **provably nothing there
to lose**, and `cmd_init` runs before the debuggee's banks have even been pushed. Everything below
is what forbids the obvious alternative — a write on the resume path — which would destroy a
debuggee's own list on every `CMD_CONTINUE`. The escape hatch at the end of this section is
**unchanged and is still the only route a Copper-using program has**; what changed is that a program
which uses no Copper no longer needs a route at all.

The plan says async break "consumes the Copper, which the debuggee may want". That is too gentle.

Both Copper instruction stores are `dpram2` instances whose CPU-facing read output is **discarded at
the top level** — `data_a_o => open` on the MSB store (`zxnext.vhd:3959-3976`) and on the LSB store
(`:3980-3998`). The NextREG read multiplexer has no `when X"60"` and no `when X"63"` entry at all,
so a read falls through to `when others => port_253b_dat <= (others => '0')` (`zxnext.vhd:6286-6287`).
The Copper's own execution pointer, `copper_instr_addr`, is consumed only as the RAM's read address
and reaches no readable register.

**So there is no path, through any port or register, by which the Z80 can read back the 1024
instructions.** The same asymmetry this project already found on the sprite upload ports `0x57` and
`0x5B` — and just as easy to miss, because `ram/dpram2.vhd:51,93` *does* provide a port-A read output;
it is the instantiation that throws it away.

**Consequence:** the debugger cannot save and restore a debuggee's Copper program. Installing our
two instructions over it is irreversible for the rest of that session. A Next program that uses the
Copper for raster effects — an ordinary thing — **cannot be debugged with asynchronous break
enabled**. This is the single strongest argument for the feature being opt-in.

**Partial mitigation, and it is genuinely partial.** NR `0x61` and NR `0x62` *do* read back
(`zxnext.vhd:6083-6087`), giving the mode bits and the address MSBs. But `nr_copper_addr` is the
**CPU-side load pointer** used when writing the list through NR `0x60`/`0x63`
(`zxnext.vhd:5418-5437`), not the running program counter. So the debugger can restore *whether* the
Copper was enabled and *in which mode*, and nothing about what it was running.

**The escape hatch worth offering users.** The two instructions do not have to come from the
debugger. A developer whose program uses the Copper can put `WAIT line,N` / `MOVE $02,$08` into
**their own** list, at a raster position of their choosing, and get asynchronous break at the cost of
a source change rather than losing the Copper entirely. That should be documented as the supported
route for Copper-using programs rather than left for someone to discover.

### 3.2 The debuggee can switch the break off silently, and the stub cannot get it back

**ANNOTATED 2026-08-10: LARGELY DEFUSED BY THE BUILD, BUT NOT ENTIRELY.** A program that installs its
own list also restarts its own list, so the NR 0x62 half is now the program's business rather than a
thing done to it behind its back. The NR 0x06 bit 3 half survives untouched: a debuggee that clears
that gate still kills its own break with no way for the stub to notice or restore it, because the
poll is what would have noticed.

Two independent ways, and the second is worse than it looks:

- **NR `0x06` bit 3** gates *every* Multiface NMI source, the Copper one included
  (`zxnext.vhd:2090`; written at `:5166`, power-on `'0'` at `:1110`). NextZXOS leaves it set, measured
  2026-08-04, so a guest inherits it — but a debuggee may clear it.
- **NR `0x62`, whenever the mode bits CHANGE.** `device/copper.vhd:69-78`: the guard is
  `if last_state_s /= copper_en_i`, and inside it the pointer is reset only when the *new* mode is
  `"01"` or `"11"`. So a debuggee that switches the Copper to a different running mode silently
  restarts our list from index 0, and mode `"00"` stops it outright — while a write of NR `0x62`
  carrying the **same** mode (re-asserting the address bits, say) leaves the pointer alone.
  Writing the list content through NR `0x60` overwrites ours in place regardless of the mode.

**The bootstrap problem is the real finding.** The plan's mitigation for NR `0x06` bit 3 is to
"re-assert from the poll". That cannot work for the Copper case and cannot work for either case once
the mechanism has actually stopped: **if the Copper is not running, the poll does not run, so there
is nothing left executing that could put it back.** Once a debuggee stops the break, only a human
pressing M1 restores it.

So the honest statement is: asynchronous break is **best-effort**. It works until the debuggee does
something that turns it off, at which point it fails **silently** — the PC's Pause simply does
nothing — and recovery needs the button the feature exists to eliminate. That belongs in the user
documentation, not only here.

### 3.3 A CPU-caused and a Copper-caused NMI are indistinguishable — and the design must not care

**This is the plan's open question 5b, and the answer is that you cannot tell them apart, ever.**

`zxnext.vhd:4775-4777` is the load-bearing line, and it had not been cited in this project before:

```vhdl
nr_wr_en  <= copper_req or cpu_req;
nr_wr_reg <= copper_nr_reg when copper_req = '1' else cpu_nr_reg;
nr_wr_dat <= copper_nr_dat when copper_req = '1' else cpu_nr_dat;
```

CPU and Copper writes are muxed onto one bus with no tag carried through. By the time
`nmi_gen_nr_mf` computes (`zxnext.vhd:3832`) it is an OR of two mutually exclusive pulses into one
wire, and that wire is the only thing reaching the latch `nr_02_generate_mf_nmi` (`:3840-3851`),
which is a single untagged bit. Nothing else records a source: NR `0xDA`'s `iotrap_cause`
distinguishes only among I/O-trap sub-causes (`:3866-3883`); NR `0xC0` carries IM2/stackless
configuration only; `nmi_state` is internal with no port; and inside `device/multiface.vhd` the input
is called `button_i` but is fed from `nmi_mf_button`, which is asserted for **any** accepted
Multiface NMI (`zxnext.vhd:2169`) — a naming trap worth knowing about.

**Why this does not block M2.** The question assumed the handler needs to know. It does not, if the
handler's contract is *"poll, and break only if there is traffic"*. A debuggee that writes NR `0x02`
bit 3 itself then costs exactly one wasted poll, which returns immediately. Design the entry path
around the poll rather than around the cause and the impossibility stops being relevant.

(NR `0x10` bit 0 is the raw, live M1 button pin — `zxnext.vhd:5923-5924` — and is the only
source-adjacent thing readable. It can corroborate "this was a button press", because a button NMI
never touches `nr_02_generate_mf_nmi` at all. It does nothing for Copper-versus-CPU.)

### 3.4 A landmine on the exit path: NR `0x02`'s bits mean opposite things read and written

The handler must clear the cause latch on the way out, or the next frame's write is not seen as a new
event. The clear is a write of NR `0x02` with bit 3 low (`zxnext.vhd:3847-3848`), and one write with
bits 4, 3 and 2 low clears the I/O-trap, Multiface and DivMMC latches together (`:3847`, `:3860`,
`:3879`). It is **not** gated by `nmi_accept_cause`, so it can happen at any point in the handler,
and nothing about `RETN` clears it automatically.

**But bits 1:0 are a trap.** Written, they *trigger* a soft or hard reset
(`zxnext.vhd:6370-6371`). Read, they are `nr_02_reset_type`, a reset-history shift register
(`:1306`, `:1732-1739`) which is **non-zero in ordinary operation** after any reset has occurred. So
the obvious "read it, modify my bit, write it back" pattern **resets the machine**.

Upstream's existing non-button path survives only because of its mask:

```asm
    in a,(c)        ; Read again
    and 10000000b   ; Preserve esp/expbus bit
    nextreg REG_RESET,a
```

`src/mf_rom.asm` — the `and 10000000b` is what forces bits 1:0 to zero. **That mask is load-bearing
and M2 must not lose it.** Prefer a literal constant over a read-modify-write here.

---

## 4. What M2 has to build

### 4.1 The entry path

`nmi66h` reads NR `0x02`, masks `00011100b` and returns unless the result is zero — it serves button
causes only, which is why bench **T4** asserts that our stub *declines* a software NMI. M2 must teach
it to accept a software cause, and ~~**invert T4 in the same change**, deliberately~~ — **ANNOTATED
2026-08-11: it did not, and the prediction was wrong rather than the change incomplete.** The poll
accepts the cause and then declines unless our image is in `MAIN_BANK` and a debuggee is running,
neither of which holds in T4's run, so T4's verdict is unchanged and only its reason moved. §0.
T4 and T6 send
different causes to the same check, so both stay; T4 becomes the assertion that the software cause is
now *taken*.

**A fast path is needed, not a widening of the existing one.** The current entry runs **82
instructions** before the dispatch decides anything — it saves the NextREG select, reads and changes
the turbo mode, polls the keyboard for Symbol Shift, and compares six magic bytes. That is
reasonable once per button press and wrong 50 times a second. The poll needs its own short route:
cause check, page in `MAIN_BANK`, check the FIFO, and get out.

**The state it needs already exists.** Whether a debuggee is running has to be decided *before*
`MAIN_BANK` is paged in — so it cannot be `prgm_state`, which lives in that bank. A flag in **MF
RAM** answers it: MF RAM is addressable throughout `nmi66h` and costs no ROM bytes, which is the same
reasoning that put `MF.nmi_slot7` there for issue #26.

### 4.2 The exit path is NOT the existing immediate return

`mf_nmi_button_pressed_immediate_return` restores the NextREG select, the turbo mode and the
Multiface paging — and deliberately **not** MMU slot 7, because it only ever runs when the debugger
itself is executing and slot 7 legitimately holds `MAIN_BANK`.

**M2's poll fires while the DEBUGGEE is executing**, so its return must put the debuggee's bank back.
Getting that wrong is exactly issue #26: a return into a context whose slot 7 you clobbered, which on
real hardware produced a machine that locked up shortly afterwards. The value needed is already
saved — `MF.nmi_slot7`, written on every NMI entry since #26's second fix.

### 4.3 The poll itself

`transport_byte_available` is O(1) in the UART build (one status read) and, in the ESP build, gates
its expensive `+IPD` scan behind the same O(1) FIFO check (`src/transport_esp.asm`). So the quiet
case — which is almost every frame — is cheap in both.

**The un-quiet case needs a decision that has not been made.** When the FIFO is non-empty the ESP
build may spend up to ~100 ms synchronising, inside an NMI, with the debuggee stopped. If the byte
was a real command that is fine, because we are about to break anyway. If it was one of the module's
unsolicited lines (`<id>,CONNECT`, `<id>,CLOSED`) it is 100 ms stolen from the debuggee for nothing —
or, if the handler breaks on any traffic rather than parsing, a **spurious break** the user did not
ask for. Choosing between "break on any byte" and "parse first, break only on a command" is M2's
design decision and both have a visible cost.

### 4.4 Installing and removing the list

**ANNOTATED: struck 2026-08-10 when the program took ownership, and REINSTATED IN PART 2026-08-15 —
but at `cmd_init`, which is the one place this paragraph did NOT propose.** The mechanism below is
what `ui.asm`'s `copper_break_install` does, verbatim; the *timing* below is what §0.1 forbids, and
forbids for §3.1's reason. Read the paragraph as correct about NR `0x61`/`0x62`/`0x60` and wrong
about when. "Nothing in `src/` touches the Copper" is no longer true — `copper_break_install`,
`copper_break_stop` and `copper_break_arm` do, and they are the only things that do.

> ~~The stub writes the list through NR `0x61`/`0x62`/`0x60` when it resumes a debuggee and stops it
> when it breaks back in.~~ NR `0x62` bits 7:6 start it (`01` = run from index 0 and loop).
> ~~Nothing in `src/` touches the Copper today — greped, no hits — so M2 owns it outright with no
> existing behaviour to preserve.~~

### 4.5 Byte budget — not a blocker, and an earlier claim of ours was wrong

`mf_nmi.bin` is `ALIGN 16`-ed and, since #26, exactly full at 320 bytes. **This project recorded on
2026-08-07 that the MF ROM half therefore "cannot grow". That is wrong**, and was corrected by
experiment on 2026-08-08: adding 16 bytes and moving `ROM_MAGIC_ADDR` down by the same 16 builds
clean, keeps the ROM at 8192 bytes, and leaves the identity block readable at file offset `0x1FE0`.

The permanent contract is the **file offset**, which is what `tools/mfselect/mfselect.c` parses — not
the address. `main.asm`'s `ASSERT` enforces exactly the relationship that preserves it, so the
failure mode is a build error rather than a silently misplaced block. The half grows in 16-byte
quanta at the cost of one constant.

**THE SECOND HALF OF THIS PARAGRAPH WAS WRONG UNTIL 2026-08-09, IN THE DIRECTION THAT MATTERS TO
M2.** It said the debugger half "has over a kilobyte of headroom in the tighter WiFi build — many
such steps". It had **119 bytes**.

`main_bank_entry` used to copy the 0x300-byte ZX font into the top of the debugger's bank at
`0xFD00 - MF.main_prg_copy` = `0xFBC0`, so the usable region really ended 736 bytes below
`ROM_MAGIC_ADDR`. **Nothing in the source emitted a byte there**, so the assembler could not see the
collision, and growth past it silently aliased the debugger's variables onto the glyph bitmaps —
issue #31, which is what the 460800 screen artefacts were.

**Issue #31 removed the buffer rather than guarding it**: the glyphs are read live from the ROM, so
the bank got its top 768 bytes back. Measured now: **WiFi 818 bytes free, UART 3201.** What is
*unchanged* is that a 16-byte step of the MF ROM half still spends 16 of them, because the image
ends at `0xE000 + 0x2000 - MF.main_prg_copy` and `ROM_MAGIC_ADDR` moves down with it. **The two
halves share one budget**, and 818 is the number M2's §4.1 fast path and its slot-7-restoring exit
have to fit inside together in the WiFi build.

One thing M2 inherits from that fix: printing now depends on MMU slot 1 and on NR `0x8C`'s Alt ROM
half, held open by `text.font_map` / `text.font_unmap`. **A poll-shaped handler that paints anything
must hold that window too** — and must give slot 1 back, which is bench check N7.

---

## 5. Timing, collisions and cost

**Deterministic.** In repeat mode the list pointer is forced to 0 at `vcount=0, hcount=0` every frame
(`device/copper.vhd:80-83`), and `WAIT` releases when `vcount = line` and
`hcount >= hpos*8 + 12` (`:91-104`). Same raster position every frame. The only jitter is ordinary
Z80 NMI latency — `/NMI` is sampled at instruction boundaries (`cpu/t80n.vhd:1663-1669`, `:1765`) —
which is not Copper-specific.

**Collisions are dropped, never queued.** A new `nmi_mf` is latched only while `nmi_activated` is
`'0'` (`zxnext.vhd:2095-2116`), and `nmi_accept_cause` is false outside `S_NMI_IDLE`/`S_NMI_FETCH`
(`:2164`). A Copper fire while the handler is still running is simply lost, with no makeup event.
Harmless for a periodic poll — the next frame's fire serves — but it means the handler's duration
directly reduces the poll rate, and a handler that ran longer than a frame would poll at half rate or
worse.

**CONFIG MODE SUPPRESSES THE POLL WHILE IT IS ACTIVE, and this repository already ships a tool that
uses config mode.** `zxnext.vhd:2102-2105` clears `nmi_mf`/`nmi_divmmc`/`nmi_expbus` continuously for
as long as `nr_03_config_mode = '1'`, and `:2156-2157` forces `nmi_state` back to `S_NMI_IDLE` — this
was established for the *button* case in
[CONFIG-MODE-ROM-REPLACEMENT.md](CONFIG-MODE-ROM-REPLACEMENT.md) §1.5 and applies identically to a
Copper-sourced pulse, which nothing had connected until now. `.mfinstall` opens that window **three
times** per install — two 4 KB passes (`tools/mfinstall/mfinstall.c:558`) plus the identity read that
makes the "Live ROM:" line accurate (`:880`), as MEMORY.md's 2026-08-06 entry records — and
NextZXOS's own boot ROM load uses it too, so a `MOVE $02,$08` landing inside one is silently lost
with no makeup event.

It is **self-recovering** — the Copper keeps running, `.mfinstall` never touches NR `0x60`-`0x64`, and
the next frame's fire is accepted — so the consequence is a poll or two missed, not a dead break. It
is recorded because "deterministic, and the only jitter is Z80 NMI latency" would otherwise be read
as stronger than it is. It is **adjacent to, and not a substitute for, the plan's still-open question
5** (does the poll interact badly with esxdos's NMI menu or DivMMC automap?), which remains
unanswered.

**MEASURED 2026-08-11, AND THE ESTIMATE WAS 6-13 TIMES TOO LOW.** `make measure-poll-cost`
(`test/copper_cost.asm`, `test/run-poll-cost.sh`): a fixed-length counting loop, two builds
differing in **one** assembler constant — the Copper list started or not — with HL snapshotted at
two frame counts and the difference taken, so the fixture's start-up and the snapshot's overhead
cancel and the shortfall is attributable to the polls alone.

| | |
|---|---|
| loop rate without the poll | 3912.1 iterations/frame |
| loop rate with it | 3903.1 iterations/frame |
| **cost** | **0.230% of a frame, ≈1288 T-states per frame** |
| clock | **28 MHz**, read off the machine (NR 0x07 = 0x33), not assumed |

Bit-identical across three runs. **The 28 MHz is a measurement and the 3.5 MHz figure is
ARITHMETIC**: the same ~1288 T-states is **1.84%** of a 3.5 MHz frame, because the poll runs at
whatever clock the debuggee is running at and a 50 Hz frame holds eight times fewer T-states there.
That is the number a contended-memory, tape or beeper program actually pays.

**So the plan's ~100-200 T-states/frame (≈0.3% at 3.5 MHz) is wrong in both halves** — six to
thirteen times low in T-states, and its percentage happened to look right only because it was
quoted against the slow clock while the real cost is a much bigger absolute number. Corrected in
`doc/ZXNEXT-REMOTE-DEBUG-STUB.md` §10 and Appendix A, annotated rather than rewritten.

**WHAT THE FIGURE DOES NOT COVER, AND IT IS MORE THAN THIS PARAGRAPH SAID UNTIL 2026-08-13: THE
LINK CHECK IS NOT IN IT AT ALL.** The sentence below reads as though `transport_poll_traffic` runs
and answers "quiet". **It does not run.** The fixture brings no debugger up, so `MAIN_BANK` holds
somebody else's bytes, and `nmi66h`'s `.software_cause` declines at its magic-number compare —
which sits *before* the `jp mf_nmi_poll` that would have led to the link at all
(`src/mf_rom.asm`). So 1288 T-states is **NMI entry + cause check + slot-7 page-in + magic-check
decline**, and nothing above it.

**Proved by control rather than by reading**, because the reading is what produced the wrong
sentence in the first place: a ~3300 T-state delay loop planted at the top of
`transport_poll_traffic` moves the measurement by **nothing** — 3903.1 iterations/frame and 1288
T-states, bit-identical, with and without. Found while measuring issue #42, whose +39 T-states the
instrument likewise cannot see.

**What that changes, and what it does not.** The 1288 is still a real per-frame cost and still the
right number for a machine with a Copper list and no debugger. What is wrong is calling it the cost
of *the poll*: a **real** session — debugger up, debuggee resumed — pays that **plus** the
`prgm_state` test and the link check, of the order of another hundred T-states by instruction
timing. **Arithmetic, measured nowhere.** An instrument that covered it would need a debugger, a
resumed debuggee and a counting loop in one run, which is `make test-pause-transparency` with a
counter — not written.

The original claim follows. It is the **decline** path only: no client is attached, so
every poll answers "quiet" and returns. A poll that breaks in costs the whole entry path, which is
a much larger number paid once rather than per frame, and nothing measures it. It is jnext rather
than silicon — legitimate here, because jnext counts the same T-states a Next does, and that is the
same entitlement the baud ceiling rests on (MEMORY.md 2026-08-09) — but no Next has run any of M2.
And **the poll is still not disableable**, which the original text below asked for.

The original text follows, for the record.

> **Cost is an estimate, not a measurement.** The plan's ~100-200 T-states/frame (≈0.3%) is plausible
> for a fast path but has never been measured, and the current entry path is far larger than that. Two
> things make a naive figure misleading: part of the entry runs at the **debuggee's** clock before the
> handler switches to 28 MHz, and the switch itself happens 50 times a second, which is a perturbation
> of a different kind from stolen cycles for anything doing contended-memory or beeper timing.
> **Measuring this belongs in M2, and the poll should be disableable.**

*(One clause of that is worth keeping rather than filing as superseded: the poll as built **does
not** switch the clock unless it breaks in — §0 — so the "speed change 50 times a second"
perturbation it warns about does not arise. What the 1288 T-states buys is stolen cycles and
nothing else.)*

---

## 6. What this document does NOT establish

**ANNOTATED 2026-08-10: the first bullet is overtaken and the rest are not.** M2 is built and runs
in the emulator — bench T9 and W8 — so "nothing here has run" is false. Everything else in this list
survives, and §0 adds three items to it: the reported PC (a standing red), the software-NMI
mis-return, and the DivMMC automap block, none of which has run on hardware either.

- ~~**Nothing here has run.** No M2 code exists.~~ Built 2026-08-10; see §0.
  ~~Every hardware claim is still VHDL rather than silicon, and **no part of M2 has run on a real
  Next.**~~ **IT HAS, 2026-08-11 — bench check H7 on the user's own Next, and it passed with its
  control.** A freely running debuggee, resumed with no breakpoint, was stopped by `CMD_PAUSE`; the
  `PC` came back at the fixture's spin and the `SP` at the fixture's own stack. So the Copper really
  does raise a Multiface NMI at 50 Hz on silicon (T5 and T9 are the emulator's), the poll really
  does serve the software cause there, and NR `0xC0` read `0x0A` — **the stackless branch of
  `save_nmi_return_address`, established on hardware** rather than in the emulator alone. What is
  still VHDL rather than silicon is everything in §0's limitation list, and the poll's per-frame
  cost has never been measured on a Next at any clock.
- ~~**The cost figure is unmeasured**, see §5.~~ **Measured 2026-08-11** — §5. What remains
  unmeasured is the cost of a poll that BREAKS IN, and anything on hardware.
- ~~**The unsolicited-line decision in §4.3 is unmade**~~ — made: break on any byte, §0. Its
  user-visible consequence stands and nothing stages it: no run here makes the module emit an
  unsolicited line while a debuggee is running.
- **jnext's Copper model has not been checked against this document.** T5 shows the NMI path works;
  nothing here confirms the emulator reproduces the NR `0x62`-restarts-the-list behaviour of
  `device/copper.vhd:69-78`, which is what §3.2's silent-failure claim rests on. A bench for M2 needs
  that to be true, or the failure mode cannot be tested headless.
- **DMA as a third writer of NR `0x02` was not traced.** If a debuggee's DMA channel could target it,
  it would land on the same undifferentiated bus as CPU and Copper. Nobody has raised it; noted so
  that the enumeration in §3.3 is not read as more exhaustive than it is.
- **No hardware.** Everything about a real Next remains to be seen, and this project has twice been
  caught by jnext sitting on the safe side of reality.
- ~~**Nothing has driven this from DeZog itself.**~~ **DeZog drove it on a real Next, 2026-08-11**:
  the fixture loaded as an ordinary program, Pause clicked, `Manual break` reported, registers and
  source view populated, Continue and Pause again, clean `CMD_CLOSE`. So the `NTF_PAUSE`
  arriving *before* its own `CMD_PAUSE` response — reasoned from CSpect's plugin and never watched
  — is watched, and the real client handles it. *(**True of the builds it was run on, and that order
  was reversed on 2026-11-29** — §0.2. The response-first order DZRP 2.2 requires has run on no Next
  and has not been driven by DeZog.)*
- **The extinguished RX-overflow diagnostic** (§0, cost 3) is reasoned from the VHDL and from the
  ordering in `mf_nmi_poll`. No run anywhere produces an overflow while a debuggee is running, so
  neither the loss nor its harmlessness has been observed.
- **The cost of a poll that BREAKS IN** — §5 measures the decline path only.

---

## 7. Recommendation — and what became of it

**ANNOTATED 2026-08-10.** Items 1 and 4 are done. Item 2 was examined and **rejected with a reason**:
T4's verdict is unchanged because the poll declines at a machine with no debugger (§0). Item 3 is
struck — the program installs the list (§4.4). Item 5 **is done**: §5 carries the measurement, and
`make measure-poll-cost` makes it re-runnable. Item 6 changes shape with §0 — what a user needs to be told is how to add the two
instructions, not what the debugger will destroy — and the HOWTO is deliberately not written here.

**ANNOTATED AGAIN 2026-08-15 (§0.1), and item 3 is the one that moves.** It is **half unstruck**: the
debugger does install the list, at **`cmd_init`** — not "around resume and break", which §0.1 shows
would destroy a debuggee's own list on every `CMD_CONTINUE`. There is still no *removal*, because
the list cannot be read and therefore cannot be edited; the **"C" key** stops the Copper instead, and
that is a blunter instrument than "remove". Item 6 moves with it: what a user needs to be told is now
mostly *nothing*, and the HOWTO leads with that.

The original recommendation follows for the record.

> Build it, **opt-in**, and document the Copper cost where a user will meet it rather than here. The
> sequence that follows from the above:
>
> 1. the fast path in `nmi66h` plus the poll-and-return exit that restores slot 7 (§4.1, §4.2);
> 2. invert T4 in the same change, deliberately (§4.1);
> 3. install/remove the Copper list around resume and break (§4.4);
> 4. decide §4.3's unsolicited-line question and write down which way and why;
> 5. measure the per-frame cost rather than inheriting the estimate (§5);
> 6. document, for users: async break destroys the Copper, can be switched off by the debuggee
>    silently, and a Copper-using program can instead carry the two instructions itself (§3.1).

---

## 8. UART MODE — IT IS ACHIEVABLE, THE BLOCKER IS OURS, AND THE ROUTING IS THE WHOLE OF THE DESIGN

**Investigated 2026-08-12, before any code, and independently reviewed. BUILT 2026-08-12, and
§8.0 below is the part to read first — it records what the build changed about this section and what
it still has not shown.** The rest of §8 is the pre-build analysis, annotated where building it
moved something and left standing where it did not. It is VHDL and source analysis, at the tiers in
the table at the end.

### 8.0 AS BUILT — two corrections to the change list, and the evidence ladder

**The design survived intact and the change list did not.** Two things §8.8 did not know:

**1. THE UART REGISTERS ARE PER-CHANNEL, SO THE WRITE ORDER IN `transport_init` IS LOAD-BEARING.**
§8.8 item 2 said the select was "zero bytes … a changed immediate". It is zero bytes and it is also
a **reorder**: 0x133B, 0x143B and 0x163B all act on whichever channel 0x153B bit 6 selects at the
instant of the access (`serial/uart.vhd:293-306`, `:311-330`, `:335-372`), and `transport_init`
wrote the frame register *before* the select. Left alone, the frame byte would land on UART0 and
UART1 would keep whatever it had.

**It would have LOOKED correct, which is why this is worth the paragraph.** 0x163B's documented
default is `0x18` and that is exactly the byte we write — so a wrong-order build works by
coincidence. And the coincidence is not even reliable: that default is restored only by
`i_reset_hard`, which `zxnext.vhd:3367` ties to the constant `'0'` ("hard_reset done by core
load"), so **no reset a guest can cause ever puts it back**. A program that had configured UART1
differently would leave the debugger running at its frame settings. The select is written first now.

*(**ANNOTATED 2026-08-15, issue #44: per-channel turned out to reach further than the write order.**
If the frame register and the prescaler belong to the channel, then so does the question of **which
channel to configure at all** — and once the channel follows the joy-port selection, a user pressing
"3" moves it. So `transport_activate` calls `transport_init` now rather than writing the select by
hand, which is what makes the selector keys configure the channel they switch to instead of leaving
it at whatever baud rate the machine happened to have. Configuring **both** channels at start-up
would have been the obvious alternative and is wrong: it writes UART0's frame and prescaler on a
joy-port build, destroying the settings of a debuggee that owns the ESP — the population the UART
build exists to serve.)*

**2. NR `0xA0` IS NOT A PRECONDITION, WHICH THE CHANGE LIST HAD AS AN OPEN RISK.**
`ports.txt:373` attaches "pi gpio must be configured for uart, see nextreg 0xa0" to 0x153B bit 6,
and if that gated the joystick path the change list would have been incomplete. It does not:
`pi_uart_en` is not a term of `uart1_rx <= joy_uart_rx when …` (`zxnext.vhd:3341`) and is scoped
entirely to `pi_uart_rx`/`pi_uart_cts_n`/`gpio_14..17` — the **else** branch, i.e. the physical
header. Nothing about NR `0xA0` has to be touched.

**Two smaller findings, both confirming rather than moving the design.** The RX engine is
unconditionally clocked and has no clock-enable at all — `i_CLK => i_CLK_28`, `i_reset_hard => '0'`,
and `uart_rx`'s state machine free-runs (`zxnext.vhd:3363`, `:3366-3367`;
`serial/uart_rx.vhd:219-224`) — which answers §8.11's second falsifier, the one named as able to
collapse the whole design. And bit 0 = 1 forces `uart1_tx_pi` idle and `pi_uart_rtr_n` "not ready" —
the exact mirror of what bit 0 = 0 does to the ESP — while GPIO *direction* is gated only on
`pi_uart_en` and is unaffected either way (`zxnext.vhd:3340-3350`, `:2323-2326`).

**A COMPLETENESS CLAIM HERE WAS WRONG AND THE REVIEW CAUGHT IT.** This paragraph said the mux
enumeration was "complete at eight signals" over `zxnext.vhd:3340-3350`. It is not: bit 0 is read
again in the **TX-out** process at `:3518-3531`, which is what decides whose transmit waveform
reaches the joystick's physical pin 7 —

```vhdl
when others =>                                  -- io mode, i.e. our two encodings
   if nr_0b_joy_iomode_0 = '0' then
      joy_iomode_pin7 <= uart0_tx;
   else
      joy_iomode_pin7 <= uart1_tx;
```

— reaching the pin through `o_JOY_IO_MODE_PIN_7` (`:1593`). **The direction of travel this whole
section is about is RECEIVE, and the send half was never traced**, so a claim of completeness had no
business being made. Traced now, by the reviewer and again here: it is **symmetric** with the RX mux,
on the same bit, and both `10100001b` and `10110001b` land in that `when others` and take the
`uart1_tx` branch. So the fix is correct and was correct — but it was correct by luck of symmetry
rather than by anything checked, which in this project is the difference that matters. *(§8.4's table
already said "TX = PIN 7 both joystick ports", inherited from upstream's own comment; that is where
the send direction had been left, and it is a statement about connectors rather than about channels.)*

**What was built.** `TRANSPORT_DEACTIVATE` keeps io mode on when `uart_joyport_selection` is 2 and
clears it otherwise (**+7 bytes**, the only real cost); `transport_activate` writes bit 0 = 1 on
**both** ports, so the ESP is no longer disturbed even transiently — a small improvement on today,
where either port idled the module's TX for as long as the debugger held the machine;
`transport_init` selects UART1 first; `show_ui` gains a row-7 line, `PC break: ready` or
`PC break: needs Joy 2`, in the UART-only text block; `ut_uart` gains `UT_transport_deactivate` and
its `UT_transport_activate` assertions move to the new NR `0x0B` values.

**THE EVIDENCE LADDER, AND THE TOP RUNG IS EMPTY.** *(It said TWO until 2026-08-13, when
`make test-uart-break` filled the **cable** row. What is left is the row above it —
`UT_transport_activate` / `UT_transport_deactivate`, which need a zsim port `uart.js` invents and
so run only under DeZog in VS Code, a manual layer nothing here drives. That is NOT the hardware
gap: hardware is owed too and is not a row in this ladder at all. An earlier version of this
parenthetical said hardware was what remained, which named the wrong rung.)*

| | |
|---|---|
| assembles, ROM 8192 bytes, in-source `ASSERT`s | **run** |
| **the WiFi ROM is byte-identical** to `main`'s, pinned — so nothing leaked across the transport boundary | **run**, `194ac424…` both sides |
| `make check-reproducible`, both variants | **run** |
| `make test` — T1-T9 against the **UART** ROM, T9 driving `mf_nmi_poll` → `transport_poll_traffic` ~400 times per run | **run, 9/9** |
| `make test-unit` — 6/6, 29 of 69 run | **run**, but see below |
| `UT_transport_activate` / `UT_transport_deactivate` — the only checks that assert the NR `0x0B` values and the resume-path behaviour | **NOT RUN.** Both read a register back through `in a,(4)`, a port `src/simulation/uart.js` invents, so the marker rule excludes them headless. They run only under DeZog + zsim in VS Code, which is a manual layer nothing here drives |
| ~~**a byte arriving on the cable while a debuggee runs — i.e. the feature**~~ | ~~**NOT RUN, AND NOT RUNNABLE HERE.**~~ **RUN, 2026-08-13 — `make test-uart-break`, checks J1-J5; J6 joined them 2026-08-15.** See §8.0.1 |

~~**So the thing this change exists to do has been demonstrated nowhere.**~~ `make test`'s T9 shows
the poll runs every frame against the UART ROM and declines correctly, which is the half that was
already true; ~~what no bench here can produce is the *stimulus*~~. §8.7's reason held until
**jnext#251** shipped the hook it asks for — a CLI-attachable serial source routed through
`inject_joy_uart_rx` and gated on `joy_uart_en()` — in **0.99.155**, with this project as its
demonstrated consumer. The `--esp`-as-a-stand-in trap §8.7 warns about is still a trap and is still
refused; what changed is that there is now a real cable to use instead.

### 8.0.1 AS BENCHED, 2026-08-13 — and the break turned out not to be the discriminator

**`make test-uart-break`, three headless runs, five checks** (`test/run-uart-break.sh`,
`test/dzrp/uart-cable.py`). **J1**: a freely running debuggee, carrying the Copper list itself and
resumed with no temporary breakpoint, is stopped by bytes on a cable in joystick socket 2 —
`MANUAL_BREAK`, `PC` at its spin, `SP` its own, still serving. **J2** is its control, W3's shape.
**J5** reads the `PC break:` row back as text. So the feature runs, on the transport dezogif
actually shipped, for the first time anywhere.

**THERE IS NO CLIENT, AND THERE CANNOT BE.** A cable in jnext is a **one-way** byte stream from a
file: the guest's replies leave through joystick pin 7 (`zxnext.vhd:3518-3531`) and reach nothing on
the host. So the commands are **pre-recorded** and the stub's answers are read back out of jnext's
own UART TX log. That works only because UART mode prefixes every reply with `MESSAGE_START_BYTE` —
upstream's documented serial extension, which makes the transmitted stream self-framing.

**AND THE BREAK CANNOT TELL THE TWO ARMS OF `TRANSPORT_DEACTIVATE` APART, WHICH WAS MEASURED
BEFORE THE BENCH WAS DESIGNED AROUND IT.** The RX FIFO is 512 bytes and **nothing drains it on the
resume path** — `restore_registers` is `transport_flush`, then the macro, and no drain
(`src/backup.asm:58-62`). The recorded stream is ~190 bytes, about 2 ms of wire at 921600, against
the several milliseconds `cmd_init` spends in `show_ui`; so the whole of it is buffered **before**
`CMD_CONTINUE` is read, and the first poll after the resume finds bytes whatever the mux is doing.
Measured: the port-1 run — which clears NR `0x0B` on resume, i.e. **exactly the pre-fix
behaviour** — breaks in and answers every command as the port-2 run does. **Shown the decisive way:
against a ROM with the fix reverted, J1 is GREEN and J3 is RED.** A bench that judged the break
alone would have been a green check that could not fail.

**SO THE DEBUGGEE IS THE WITNESS.** NR `0x0B` reads back —
`port_253b_dat <= nr_0b_joy_iomode_en & '0' & nr_0b_joy_iomode & "000" & nr_0b_joy_iomode_0`,
`zxnext.vhd:5914` — so the fixture's **first instruction after the resume** reads it and stores it,
and that byte comes back afterwards as an ordinary `CMD_READ_MEM`. It is what the macro left,
sampled by the debugged program itself at the only moment that matters, and it is immune to the
FIFO, to the pacing and to when the poll happens to fire.

| | NR `0x0B` witnessed | |
|---|---|---|
| **J3** joy port 2, the shipped default | **`0xB1`** | io mode on, socket 2, UART1 — the cable's RX lives |
| **J4** joy port 1 | **`0x00`** | io mode off — the pre-fix behaviour, from **shipped bytes** |

J4 needs no probe ROM, because the macro still clears NR `0x0B` on every selection but 2 and that is
what it used to do unconditionally; it is simultaneously state 1 of the HOWTO's seven. **The two
constrain the macro from both sides**, which is issue #27's guard-too-wide lesson: an over-wide
"keep io mode on every port" probe passes J3 and takes **J4** red at `0xA1`.

**WHAT THIS STILL DOES NOT SHOW.** A byte arriving **strictly after** the resume — the FIFO makes
that unstageable here, so J1 is the poll → break → notify path running against a live debuggee on
this transport, and J3 is the RX source surviving the resume; the feature is those two facts
together and neither alone is it. **Whether joystick socket 1 can receive at all**, which is DB9
wiring the VHDL cannot settle and which upstream's own comment denies (§8.10) — if upstream is
right, run 3's delivery is an emulator artefact, though J4's subject is the witnessed register
rather than anything arriving. And **hardware**, where acceptance route 1 of issue #43 — a cable on
a real Next — is still open and still blocked on a rig.

**AND `TRANSPORT_DEACTIVATE` IS NOT REACHED BY ANY HEADLESS RUN AT ALL**, which is worth separating
out because it is the one line whose behaviour actually changed. It runs only from
`restore_registers`, which is reached only from `cmd_continue`, which needs a DZRP client — and
**no bench anywhere has ever driven the UART transport with one**, in jnext or on hardware (plan
§M1: "nothing here can drive that transport headless"; the hardware bench is `NEXT_IP` and WiFi-only).
Its logic is asserted by `UT_transport_deactivate` and that case cannot run headless either. The
honest statement is that this change is **carried by inspection and by the unchanged benches not
regressing**, and that its acceptance test is a serial cable on a real Next.

> **SUPERSEDED 2026-08-13, and the first half more completely than the second.** `make
> test-uart-break` drives the UART transport with a (pre-recorded) DZRP client and **executes
> `TRANSPORT_DEACTIVATE` on both of its arms**, so "reached by no headless run" and "carried by
> inspection" are both retired — see §8.0.1. What survives verbatim is the **acceptance test**: a
> serial cable on a real Next is still owed and still blocked on a rig, and `UT_transport_deactivate`
> still cannot run headless. The paragraph is kept because it is what the change shipped on, and
> because its middle sentence is still the reason the bench had to be built the way it was.

**The precedent that cuts the other way, and it is this project's own.** Issue #16 *declined* a fix
because `AT+CIPCLOSE=<id>` existed in no bench, which would have meant shipping Z80 nothing could
execute (MEMORY.md 2026-08-05). This is not that: the Z80 here is executable and mostly already
executed — `transport_poll_traffic` runs ~400 times in every T9 run today. What is missing is a
stimulus a human with a cable can supply in a minute. That is a weaker gap than #16's, and it is
still a gap.

**A SPURIOUS-BREAK SOURCE THIS SECTION HAD NOT NAMED**, found in review. `transport_init` selects
UART1 permanently, whatever port is chosen. On the **port-1 and no-port** selections io mode is
cleared on resume, and in that state `uart1_rx <= pi_uart_rx` (`zxnext.vhd:3341`, else branch) — so
the poll is reading the **Raspberry Pi header**, and a device sending on it would break a debuggee in
with nobody having asked. Narrow (Pi header hardware, plus a UART build, plus port 1 or none, plus a
running debuggee, plus NR `0xA0` configured for it) and benign at worst — an unwanted stop, not
corruption — and it is the same class as the accepted cost in §0: `transport_poll_traffic` is O(1) by
contract and cannot tell a `CMD_PAUSE` from anything else that arrives.

**It is a MOVE rather than a new exposure, which is worth stating precisely.** Before this change the
poll read UART0, whose RX with io mode cleared is `i_UART0_RX` — **the ESP-01 pin**. So the same shape
existed and pointed at the module instead; in practice nothing arrives from either, because the
serial build never brings the ESP up and nothing here configures NR `0xA0`. Unstaged by any run, in
either direction.

> **AND THOSE TWO PARAGRAPHS ARE THE WHOLE OF ISSUE #44, WRITTEN DOWN AND MIS-FILED.** They identify
> the exact mux line, the exact selections, and the exact pin the poll moved onto — and then weigh
> only what a **spurious** byte might do, calling it "benign at worst" and "a move rather than a new
> exposure". Both halves are true of a spurious byte and neither is true of a **wanted** one:
> `i_UART0_RX` is the WiFi connector **CN9**, which is where upstream's own serial adapter goes
> (`documentation/Design.md:17-20` — the joy port is the alternative *to* it), so the same sentence
> that says the poll stopped listening to the ESP pin also says it stopped listening to the cable.
> **The "no joystick port" selection received nothing at all**, reported by Maziac on real hardware
> on 2026-08-15 and fixed the same day: the channel follows the selection now — UART1 for joy ports
> 1 and 2, UART0 otherwise — so with io mode off there is no ESP to sever and that case is
> upstream's behaviour exactly. Bench: `ut_uart.UT_transport_channel_follows_selection`, headless.
>
> **What survives untouched is the spurious-break exposure itself**, which is still real, still
> narrow, and now confined to the **port-1** selection: with a joy port chosen the channel is UART1
> whether io mode is on or off, so a device on the Pi header could still break a debuggee in. Port 2
> keeps io mode across a resume and so keeps reading the joystick pin; no-port now reads CN9, where
> the peer is the debugger's own client. Unstaged by any run, as before.
>
> **The lesson is about the shape of the miss rather than the mux.** Nothing here was unknown or
> uncited. What went wrong is that a finding was filed under the first consequence somebody thought
> of, and the sentence "the poll now reads a different pin" was never asked the second question —
> *what was arriving on the old one?* A cost paragraph that enumerates who might send is not the
> same as one that enumerates who used to.

This document, the plan and the HOWTO all say asynchronous break is a WiFi-mode feature. The
mechanism they give for that has always been cited correctly. **What was underclaimed is whether it
is fixable, and the answer is that it is, cheaply — but not by the obvious change.**

### 8.1 The hypothesis that was tested, and disproved

The Next has two UARTs. UART0 is wired to the ESP-01; UART1 can be redirected to the joystick port.
UART1 is a UART, so it has an RX FIFO and a byte-available bit — so poll *that* and the serial build
gets PC-initiated break too.

**It does not work, and one line says why.** `zxnext.vhd:3536`:

```vhdl
joy_iomode_uart_en <= '1' when nr_0b_joy_iomode_en = '1' and nr_0b_joy_iomode(1) = '1' else '0';
```

That term appears in **both** UARTs' joy-port mux legs, `zxnext.vhd:3340-3341`:

```vhdl
uart0_rx <= joy_uart_rx when joy_iomode_uart_en = '1' and nr_0b_joy_iomode_0 = '0' else i_UART0_RX;
uart1_rx <= joy_uart_rx when joy_iomode_uart_en = '1' and nr_0b_joy_iomode_0 = '1' else pi_uart_rx;
```

`joy_iomode_uart_en` has exactly one assignment and `joy_uart_rx` exactly one, with exactly those two
uses — verified exhaustively by grep, twice, not spot-checked. So NR `0x0B` decomposes as: **bits 7
and 5 are the enable, bit 4 picks the connector** (0 = left, 1 = right, `zxnext.vhd:3538-3539`),
**and bit 0 picks which UART receives the pin** (`nextreg.txt:198-202` corroborates independently).
`nextreg REG_JOYSTICK_IO_MODE,0` clears the enable and severs the pin from **both** UARTs at once.

**UART1's FIFO was never the obstacle**, and it is not deficient in any respect: 512-byte RX and
64-byte TX per channel, verified at the FIFO instantiations rather than only at the header comment
(`serial/uart.vhd:419`, `:604`, `DEPTH_BITS => 9`; `:486`, `:671`, `DEPTH_BITS => 6`), one
`in a,(0x133B)` gives the selected channel's byte-available bit (`:365-376`), and a status read
clears only *that* channel's sticky overflow and framing bits, because the two falling-edge signals
are disjoint and gated on the select (`:254-255`, `:265-266`).

### 8.2 THE REAL BLOCKER IS `TRANSPORT_DEACTIVATE`, AND IT IS FOUR BYTES WITH ONE CALL SITE

`src/backup.asm:62` invokes it on the resume path; `src/transport_uart.asm:39-42` is the whole of it:

```asm
    MACRO TRANSPORT_DEACTIVATE
    nextreg REG_JOYSTICK_IO_MODE,0
    ENDM
```

That is the entire reason a cable byte has nowhere to land while a debuggee runs. The macro's own
header comment already says so and already cites `zxnext.vhd:3340`, `:3536` — **so the mechanism was
never mis-recorded.** What was wrong is the framing elsewhere: the plan's §4.3 says PC-initiated
break is absent from UART mode "for a concrete reason, not by choice", and this document's own §0
cost list calls it a WiFi-mode feature in practice. Both read as an architectural constraint. It is
a `nextreg` in a macro with one caller, entirely inside this project's control.

**And the poll it would feed is already built and already correct.** `src/transport_uart.asm:339-345`:

```asm
transport_poll_traffic:
transport_byte_available:
    ld a,HIGH UART_TX
    in a,(LOW UART_TX)
    bit UART_RX_FIFO_EMPTY,a
    ret
```

O(1), non-consuming, one routine under two labels, with a comment already citing the sticky-bit
hazard. `mf_nmi_poll` (`src/mf.asm:232-273`) calls it with no `ROM_VARIANT` test, so the poll is
already transport-agnostic. **The UART side of asynchronous break is shipping dead code**, unreachable
only because the RX source is severed before it can ever see a byte.

So the minimal change is **negative bytes** — it removes a four-byte `nextreg`.

### 8.3 BUT THE MINIMAL CHANGE IS THE WRONG CHANGE: WITH BIT 0 CLEAR IT PERMANENTLY SEVERS THE ESP

This is the finding that decides the design, and it was missed by the investigation and caught by its
reviewer. `zxnext.vhd:3343`, `:3349`:

```vhdl
uart0_tx_esp   <= '1' when joy_iomode_uart_en = '1' and nr_0b_joy_iomode_0 = '0' else uart0_tx;
esp_uart_rtr_n <= '1' when joy_iomode_uart_en = '1' and nr_0b_joy_iomode_0 = '0' else uart0_rx_rtr_n;
```

Both conditioned on **bit 0 = 0**, and traced through to the top-level ports that physically reach
the module (`zxnext.vhd:1611-1612`, `zxnext_top_issue4.vhd:1917-1918`). While io mode is active with
bit 0 clear, the line to the ESP-01's RX pin is **held idle and the module is told "not ready"**.

**And bit 0 clear is exactly what we write.** `src/transport_uart.asm:588`, `:594`:

```asm
    nextreg REG_JOYSTICK_IO_MODE,10100000b  ; Left joy port
    nextreg REG_JOYSTICK_IO_MODE,10110000b  ; Right joy port
```

Today that costs a debuggee nothing lasting, because io mode is only active while the debugger holds
the machine and the debuggee gets the ESP back the moment it resumes — through the very
`TRANSPORT_DEACTIVATE` §8.2 wants to stop calling. **Stop calling it and the loss becomes permanent,
for the whole session, for precisely the population the UART build exists to serve.** `CLAUDE.md`'s
risk table states that population outright: *"for a debuggee that owns the ESP, the serial ROM is the
answer, not a workaround."* The cheap fix would take the answer away.

**Routing to UART1 — bit 0 = 1 — leaves both signals untouched**, because both conditions are false
when bit 0 is set. So the hypothesis in §8.1 picked the right lever and the wrong reason: UART1 is not
better because of its FIFO, it is better because it is **the only routing that does not sever the
ESP**. What it costs instead is the Raspberry Pi header UART, which is far rarer on a real Next than
ESP-01 WiFi, and which a debuggee wanting one can still have by declining the feature.

**DECIDED (user, 2026-08-12): UART1 ON THE SECOND JOYSTICK PORT, LEAVING THE FIRST FOR THE DEBUGGED
PROGRAM.** So both halves of NR `0x0B` move away from what is written today, and the value is one bit
from an encoding the stub already emits. Derived from the field decode at `zxnext.vhd:5201-5203`
(`nr_0b_joy_iomode <= nr_wr_dat(5 downto 4)`, so that vector's bit 0 is register **bit 4**) together
with `:3538` (`nr_0b_joy_iomode(0)` = 1 selects `i_JOY_RIGHT`) and `nextreg.txt:192-202`:

```
    10110001b       bit 7   = 1     enable i/o mode
                    bits 5:4 = 11   uart on the RIGHT joystick port   (joy port 2)
                    bit 0   = 1     redirect UART1 to the joystick    (leaves the ESP alone)
```

against today's `10110000b` for the right port — **bit 0, and nothing else.**

**What the decision buys, and it is both halves of the problem at once.** Bit 0 = 1 keeps
`uart0_tx_esp` and `esp_uart_rtr_n` out of the branch that idles them (§8.3), so a debuggee that owns
the ESP is unaffected for the whole session. And the connector choice leaves **joy port 1 untouched
hardware**, so a program reading Kempston there has a fully working joystick — which §8.4 shows was
never gated on NR `0x0B` in the first place.

**Two consequences to carry into the build.** The cable must be on **joy port 2**: the enable is
global and the mode field names exactly one connector, so there is no configuration in which the
cable is on port 1 and port 2 stays a UART. Since `uart_joyport_selection` already lets a user choose
port 1, port 2 or neither, **asynchronous break in UART mode is available only on the port-2
selection**, and the UI and the HOWTO have to say so. And the loss in §8.4 is now confined to what
NR `0x0B` does globally — the keyboard-mapped joystick types and the MD extended buttons — rather
than to a connector, which is a smaller statement than §8.4's table makes on its own.

### 8.4 What leaving io mode on costs the debuggee, and it is less than this project assumed

| | |
|---|---|
| Kempston (`0x1F`) and MD (`0x37`) port reads | **still work**, both connectors, directions and both fire bits |
| Sinclair / Cursor / user-defined joystick types | **dead** — no keypresses injected |
| MD 6-button extended buttons | **read as 0**, both connectors |
| The connector carrying the cable | has a cable in it, not a joystick — nothing is lost |
| Leaving io mode later | ~64 scan lines of dead joystick |

The port decode is **not gated on NR `0x0B` at all** — `zxnext.vhd:3471-3494` mentions only NR `0x05`,
and all 20 references to `nr_0b_joy_iomode*` in `zxnext.vhd` were enumerated to confirm none reaches
that block. What io mode changes is the *content* of `i_JOY_LEFT`/`i_JOY_RIGHT`:
`input/md6_joystick_connector_x2.vhd:108-109` forces the scan state's high bits, `:188-190` then
publishes `"000000" & not joy_raw` — six raw bits kept, bits 11:6 zeroed. The keyboard-mapped types
die at `input/membrane/membrane_stick.vhd:190`, fed from `zxnext_top_issue4.vhd:1855`
(`i_joy_en_n => zxn_joy_io_mode_en`) — **a naming trap: an `_n` port driven by an active-high signal.
The logic is right and the name is wrong.** All of it corroborated in words, independently of any
VHDL trace, by `nextreg.txt:203-206`.

**AND THE DEBUGGEE ALREADY LOSES THOSE WHILE THE DEBUGGER IS STOPPED.** `transport_activate` is called
from `src/main.asm:194`, `src/mf.asm:148` and `src/breakpoints.asm:250` — every entry — and writes
bit 7 whenever `uart_joyport_selection` is 1 or 2. So clearing NR `0x0B` on resume buys the debuggee
its Sinclair/Cursor joystick back only *between* breaks. The ~64 scan lines
(`nextreg.txt:206`) matter only if anyone ever makes the feature toggle-able rather than sticky.

### 8.5 Two pre-existing defects found on the way, one of them in SHIPPED code

**1. Neither poll protects the `0x153B` UART-select register — including the WiFi one that ships
today.** `transport_poll_traffic` reads `0x133B` and never touches the select; the stub sets it once,
in `transport_init`. A debuggee that writes `0x153B` to talk to a peripheral therefore redirects the
poll to the other channel's status, silently. **This is not a cost of the UART fix**: the shipped
`transport_esp.asm` poll does the identical raw `in` with no protection, so **a debuggee can blind M2's
asynchronous break today**. It is unreachable in UART mode only because the poll cannot see a byte at
all. `0x153B` is readable — bit 6 gives the select, and a write with bit 4 clear changes only the
select and leaves both prescalers alone (`serial/uart.vhd:280-287`, `:355`, `:373`,
`ports.txt:368-372`) — so save/force/restore is implementable, and it is wanted in **both** transports.

> **FIXED, issue #42, build `00.24`, and the framing above is the half worth keeping.** Both polls
> borrow the select for their one status read and hand it straight back, and `transport_activate`
> reclaims it at every entry. **+37 bytes in each ROM**, measured; WiFi headroom 178 → **141**.
>
> **THE ARGUMENT FOR FIXING RATHER THAN DOCUMENTING, because "just document what the debuggee may
> not touch" was the obvious cheaper answer and was put explicitly** (user, 2026-08-13). Three
> things decided it. `0x153B` is a **shared pointer, not a resource we own** — everything else on
> that list (slots 6/7, the AltROM, NR `0x06` bit 3) is something the debugger is *using*, whereas
> here we own UART0 and the pointer is merely how the CPU says which channel it means; forbidding
> writes to it charges the debuggee for a UART we are not touching. It is better described as **our
> own read being under-specified** than as the debuggee misbehaving: `in a,(0x133B)` means "the
> status of whichever channel is selected" where it intends "of ours", and those coincide only by
> luck. And this codebase already answers exactly this shape with force-and-restore three times —
> `screen_map` (#28), `text.font_map` (#31), and the slot-5 borrow C22/C23 use — with #28 having
> settled *when* to check-and-abandon (a cosmetic row) versus force-and-restore (something that
> must work). A Pause that silently does nothing is the second.
>
> **THE HALF THAT WAS NOT FIXED, deliberately: the debuggee's selection is not preserved across a
> break.** `transport_activate` forces ours and nothing restores theirs, so a program using the
> other UART must re-select after any break. Saving it *there* would be issue #26's defect one
> register along — that routine also runs when the debugger is already executing (`main.asm`'s path
> through `drain_main` and `cmd_close`), where the value it would read is its own — so the capture
> belongs with the other `backup.*` break-time state, which is a different change to a different
> file. Same shape as `backup.io_next_reg`. It is in the HOWTO as a thing users are told.
>
> **AND `transport_activate` HAD TO MOVE TOO, WHICH THE ITEM ABOVE DID NOT FORESEE.** Guarding only
> the polls is not a smaller fix, it is a **worse** one: the select is established exactly once, in
> `transport_init`, so a debuggee that moved it and then stopped would hand the debugger a link
> whose every read and write went to the other UART. Poll-only would therefore have turned "Pause
> does nothing" into "Pause stops the machine and the debugger never speaks again".

**2. Any reset silently reverts NR `0x0B`.** `zxnext.vhd:4939-4941` resets
`nr_0b_joy_iomode_en <= '0'`, `iomode <= "00"`, `iomode_0 <= '1'`. So a reset — the debugger's own `R`
key, or one the debuggee causes — disarms the break until the debugger next takes control and
`transport_activate` re-asserts it. That is the same silent-death shape §3.2 documents for NR `0x06`
bit 3, and it belongs in the HOWTO's list of states in which the break will not fire. **The HOWTO is
deliberately not edited here.**

### 8.6 Still no UART path to NMI, so the Copper is still required

`zxnext.vhd:1941-1944` puts both UARTs' RX requests in `im2_int_req`, the **maskable** IM2 bus;
`nmi_activated` has exactly three terms and none is UART-derived (`:2093`, set at `:2107-2112`). §2's
table is unchanged and the Copper remains the only periodic NMI source. Nothing in this section
changes ~~the debuggee's obligation to install the two Copper instructions~~ **who installs the two
Copper instructions — which moved on 2026-08-15 for a reason of its own (§0.1): the debugger
installs them at `cmd_init` on a first attach, and only a Copper-USING program still carries its
own.** The point that survives is the one this sentence was making: a list has to come from
*somewhere*, because there is no UART route to NMI to fall back on.

### 8.7 IT CANNOT BE TESTED IN jnext TODAY, AND A BENCH THAT FAKED IT WOULD BE GREEN AGAINST A BROKEN MUX

> **SUPERSEDED 2026-08-13 — jnext#251 LANDED AND THIS SECTION IS THE SPECIFICATION IT WAS BUILT
> TO.** Everything below was written as a request, and it was granted in jnext 0.99.155: the hook is
> gated on `joy_uart_en()` (bits 7 **and** 5, citing VHDL:3537) rather than `iomode_en()`, the channel
> comes from `iomode_0()`, the **connector** gate is applied separately in the source's own sink
> because `joy_uart_rx` is the line *after* the connector mux, and `delivered()`/`dropped()` counters
> exist so a bench can assert the stream really reached the guest. CLI: `--joy-uart-rx`,
> `--joy-uart-rx-delay-frames`, `--joy-uart-connector`.
>
> **`make test-uart-break` is the consumer** (issue #43, §8.0.1). The warning in this section's title
> was not wasted: the bench it produced does **not** judge the break alone, precisely because a bench
> that did would be green against a broken mux — measured, J1 green with J3 red against a ROM with the
> fix reverted. Kept unedited below because it is the argument that shaped what was asked for and what
> was built.

jnext models the decision correctly — `src/input/iomode.h:87-88` computes bit 7 **and** bit 5, citing
`zxnext.vhd:3537`. But:

- `Emulator::inject_joy_uart_rx` (`src/core/emulator.h:917-922`) gates on `iomode_en()`, which is
  **bit 7 alone** (`iomode.h:117`) — more permissive than the hardware, two lines below a method that
  gets it right;
- its **only callers anywhere** are jnext's own unit test (`test/uart/uart_integration_test.cpp:650`,
  `:661`, `:671`). No CLI option attaches a serial source to the joy port;
- the ESP device's sink injects unconditionally (`src/peripheral/uart.cpp:797-798`) with no reference
  to io mode anywhere in that file, where `zxnext.vhd:3340`/`:3343` make the native path unreachable in
  that state.

**So a bench that used `--esp` as a stand-in for a cable would pass even if the mux were completely
wrong** — the "green check that cannot fail" this project refuses. The Z80 half is testable now (a
probe ROM with the macro emptied, run under T9's Copper fixture, asserting the fixture runs free and
slot 7 and the NextREG latch come back intact); the **mux** half is blocked on a jnext feature — a
CLI-attachable serial device routed through `inject_joy_uart_rx`, gated on `joy_uart_en()` rather than
`iomode_en()`. Same shape as jnext#210 and jnext#211, with this project as the demonstrated consumer.

### 8.8 What a change would look like, and it is NOT the 11 bytes first estimated

1. `TRANSPORT_DEACTIVATE` stops clearing NR `0x0B` — **−4 bytes**.
2. `transport_activate` writes **`10110001b`** — UART1 on joy port 2, §8.3's decision — and
   `transport_init` selects the matching channel in its `UART_SELECT` write. **Zero bytes** for the
   first (a changed immediate) and zero for the second, and it carries the whole of §8.3's argument.
   ~~The port-1 encoding (`10100000b`) has no async-break form, per §8.3's second consequence.~~

   **ANNOTATED AS BUILT — both halves of this item moved; see §8.0.** The select write is zero bytes
   *and a reorder*, because the frame and prescaler registers are per-channel and were being written
   before the select. And **port 1 became `10100001b` rather than staying `10100000b`**: it has no
   async-break form, which is what §8.3 decided and is unchanged, but there is no reason for it to go
   on severing the ESP while the debugger holds the machine either. Bit 0 = 1 on both ports means
   `transport_activate` no longer disturbs the module at all, on any selection, and the port-2-only
   restriction is carried entirely by `TRANSPORT_DEACTIVATE` — one place instead of two.
3. Both polls save, force and restore `0x153B` — §8.5, wanted in the WiFi build too, and the honest
   estimate is 15-20 bytes rather than 8, since it must also read NR `0x0B` to know which channel to
   force.

   **BUILT (issue #42, `00.24`) AT +37 BYTES PER ROM, AND BOTH HALVES OF THAT ESTIMATE WERE WRONG.**
   It does **not** read NR `0x0B`: `transport_init` selects one channel unconditionally per variant
   — UART1 in the serial build, UART0 in the WiFi one — so which channel is ours is a **build-time
   constant**, and the premise that it varies with the joy-port selection was superseded by §8.0's
   own item 1 before this item was read again. And the count is 37 rather than 15-20, because the
   fix is in three places and not one: the borrow in each poll (30 bytes) **plus** a reclaim in
   `transport_activate` (7) without which the guard is worse than useless — see §8.5.
4. The HOWTO gains two states: the program must not write NR `0x0B`, and a reset disarms the break.

`commands.asm`, `message.asm`, `breakpoints.asm`, `main.asm`, `backup.asm` and `mf.asm` are all
untouched, so the WiFi ROM should stay byte-identical except for item 3 — which is the mirror image of
the usual proof, and is itself the evidence that nothing leaked across the transport boundary. The
entry and exit choreography was traced and is clean: `.poll_decline` and `.return_to_interrupted`
(`src/mf_rom.asm:239-243`, `:156-166`) touch MMU slot 7 and the NextREG select latch and never
NR `0x0B`, and `transport_activate` is idempotent.

### 8.9 What this section does NOT establish

- **That any of it works.** ~~Nothing has run.~~ **BUILT 2026-08-12 and the benches are green, which
  is a much weaker statement than it sounds — see §8.0's ladder.** What has run is everything that
  was already true: the poll, the entry and exit choreography, T1-T9 against the UART ROM. ~~What has
  run **nowhere** is a byte arriving on the cable while a debuggee is running, and
  `TRANSPORT_DEACTIVATE` — the one line whose behaviour changed — is reached by no headless run at
  all, because it needs a DZRP client on the serial transport and nothing here has ever been one.
  The mux half needs §8.7's jnext hook~~ — **BENCHED 2026-08-13, §8.0.1: `make test-uart-break`
  stops a freely running debuggee with bytes on the cable and executes both arms of the macro,
  because §8.7's hook shipped as jnext#251.** What is still owed is **a cable on a real Next**,
  and what no bench here can stage is a byte arriving **strictly after** the resume — the RX FIFO
  is not drained there, so the break is green against the pre-fix ROM too and the discrimination
  had to come from the debuggee witnessing NR `0x0B`.
- **Anything about a real Next.** And the precedent to keep in mind is this project's own:
  `doc/CONFIG-MODE-ROM-REPLACEMENT.md` was a five-times-reviewed VHDL analysis, correct in every
  mechanical claim, and defeated by a **NextZXOS runtime** fact no VHDL line could show. "Confirmed in
  the VHDL" is necessary and not sufficient.
- **Whether a real joystick on the free connector reads reliably while io mode is on.** The cost table
  in §8.4 depends on it, and only hardware can say. Pin 7 there carries the UART TX waveform instead
  of the MD select strobe — same pin, same direction (`zxnext_pins_issue4.xdc:211`, `:537-543`) — and
  what a given third-party pad does with that is unknown.
- **Board revisions other than issue 4.** `zxnext_top_issue2.vhd` and `_issue5.vhd` were not read.
- **Whether the ESP trade is acceptable to a user.** §8.3 makes it avoidable, which is why the routing
  matters; it is still a judgement and not a measurement.

### 8.10 Tier of every claim

| Claim | Tier |
|---|---|
| **0x133B, 0x143B and 0x163B are all PER-CHANNEL**, selected by 0x153B bit 6 at the instant of access — so the select must be written before the frame register | **verified** — `serial/uart.vhd:293-306`, `:311-330`, `:335-372`, `:387-388`, `:572-573` |
| **0x163B's `0x18` default is restored only by `i_reset_hard`, which is tied to the constant `'0'`** — so no guest-causable reset ever restores it | **verified** — `serial/uart.vhd:296-299` against `zxnext.vhd:3367` |
| **NR `0xA0` does NOT gate the joystick-routed `uart1_rx`** — `pi_uart_en` is not a term of that mux | **verified** — `zxnext.vhd:3341` against `:2278-2333`; corrects the natural reading of `ports.txt:373` |
| **UART1's RX engine is unconditionally clocked**, with no clock-enable anywhere, and is stalled only by `i_reset` or the frame register's own bit 7 | **verified** — `zxnext.vhd:3363`, `:3366-3367`; `serial/uart.vhd:38-42`; `serial/uart_rx.vhd:219-224`. Answers §8.11's second falsifier |
| Bit 0 = 1 forces `uart1_tx_pi` idle and `pi_uart_rtr_n` not-ready — the mirror of what bit 0 = 0 does to the ESP — and GPIO **direction** is unaffected either way | **verified** — the eight muxes at `zxnext.vhd:3340-3350`; `:2323-2326` against `:2328-2331` |
| **The SEND direction is symmetric with receive**: in io mode the joystick's pin 7 carries `uart1_tx` when bit 0 = 1 and `uart0_tx` when it is 0, so both of our encodings transmit from UART1 | **verified** — `zxnext.vhd:3518-3531`, reaching the pin at `:1593`. **Found in review; §8.0's earlier claim that the enumeration was complete over `:3340-3350` was wrong**, and the send half had not been traced at all |
| ~~With port 1 or no port selected~~ **With port 1 selected**, the poll reads UART1 fed from the **Pi header**, so a device there could cause a spurious break | **verified** as a mechanism — `zxnext.vhd:3341` else branch — and **unstaged by any run**. A move rather than a new exposure: before this change the same shape pointed at the ESP-01 pin through UART0. **The no-port half of this row was ISSUE #44 and is fixed**: that selection reads UART0 again, i.e. CN9, where the peer is the debugger's own client — see §8.0 |
| **The channel follows the joy-port selection**: UART1 for ports 1 and 2, UART0 otherwise, because with io mode off `uart0_rx` is CN9's pin and `uart1_rx` is the Pi header's | **verified**, VHDL — `zxnext.vhd:3340-3341` — and the defect it repairs was **reported on hardware** (Maziac, 2026-08-15: the no-port selection received nothing). The fix is exercised headless by `ut_uart.UT_transport_channel_follows_selection`, shown red against a build with the channel forced back; **the CN9 path itself has still been received on by no run here**, since jnext has no PCB serial adapter and `jnext#251`'s injection is gated on io mode being on |
| In io mode both connectors are sampled alternately, so the core is symmetric and either could carry RX | **verified** — `input/md6_joystick_connector_x2.vhd:106-117`, `:180-195`. **But the DB9 wiring is not in the VHDL**, and upstream's own `transport_activate` comment says "RX = PIN 9 Joystick 2" — so whether port 1 can receive at all is **unverified** and only hardware can say |
| Both UARTs' joy routing share `joy_iomode_uart_en`; NR `0x0B` = 0 severs both | **verified**, VHDL — `zxnext.vhd:3536`, `:3340-3341`, sole assignments and sole uses |
| Bit 7+5 enable, bit 4 connector, bit 0 channel | **verified** — `zxnext.vhd:3538-3539`, `:5201-5203` + `nextreg.txt:198-202` |
| UART1 has a 512-byte RX FIFO and an identical one-read status bit | **verified** — `serial/uart.vhd:419`, `:604`, `:365-376` |
| A status read clears only its own channel's sticky bits | **verified** — `serial/uart.vhd:254-255`, `:265-266` |
| `0x153B` is readable; a bit-4-clear write changes only the select | **verified** — `serial/uart.vhd:280-287`, `:355`, `:373` + `ports.txt:368-372` |
| **With bit 0 clear, io mode idles the ESP TX line and de-asserts its RTR** | **verified** — `zxnext.vhd:3343`, `:3349`, traced to `:1611-1612` and `zxnext_top_issue4.vhd:1917-1918` |
| We write bit 0 clear today | **verified** — `src/transport_uart.asm:588`, `:594` |
| Kempston/MD decode is not gated on NR `0x0B`; io mode zeroes only bits 11:6 | **verified** — `zxnext.vhd:3471-3494`; `md6_joystick_connector_x2.vhd:100`, `:108-109`, `:188-190` |
| Keyboard-mapped joystick types produce nothing in io mode | **verified** — `membrane_stick.vhd:190` + `zxnext_top_issue4.vhd:1855`, corroborated by `nextreg.txt:203-206` |
| The debuggee already loses those while the debugger is stopped | **verified** — `src/main.asm:194`, `src/mf.asm:148`, `src/breakpoints.asm:250` |
| Any reset reverts NR `0x0B` to disabled | **verified** — `zxnext.vhd:4939-4941` |
| No UART path reaches NMI | **verified** — `zxnext.vhd:1941-1944`, `:2093`, `:2107-2112` |
| The UART poll already exists and is already the right shape | **verified**, source — `src/transport_uart.asm:339-345`, `src/mf.asm:232-273` |
| ~~Neither poll protects `0x153B`, the shipped WiFi one included~~ — **FIXED, issue #42, `00.24`**: both polls borrow it and `transport_activate` reclaims it | **verified**, source; and the defect **measured** — bench W9 red against `main`'s ROM, green after |
| **The hardware reports the select in BIT 6 of a `0x153B` read** — and jnext reported it in BIT 3 until 0.99.155 | **verified** — `serial/uart.vhd:355` (`"00000" & …`) and `:371` (`"01000" & …`), corroborated by `ports.txt:370`; against jnext's then-`(select_ ? 0x08 : 0x00)`, whose WRITE path took bit 6 correctly. **Measured then**: the shipped 0x40 mask could not make W9 green and a `SELECT_MASK=0x48` build could, one constant apart. **jnext#253 fixed the read-back**, so the seam is deleted and W9 runs the SHIPPED ROM — re-measured red-first against the pre-#42 ROM with W8 green in the same run. **Still VHDL-only on silicon**: jnext agreeing with the VHDL is two readings of one source |
| **`make measure-poll-cost` never reaches `transport_poll_traffic`** — its 1288 T-states is the entry-plus-magic-check decline, taken with no debugger up | **verified by control** — a ~3300 T-state delay loop planted in that routine moves the reading by **nothing** (3903.1 iterations/frame either way). So the cost of the link check itself is measured **nowhere**, and #42's +39 T-states on the common path is **arithmetic** |
| ~64 scan lines of dead joystick on leaving io mode | **register documentation only** — `nextreg.txt:206`; no VHDL found for the figure |
| jnext models the mux correctly but injects only from its own tests, gated on bit 7 alone | **verified**, jnext source — `iomode.h:87-88`, `:117`; `emulator.h:917-922`; `uart.cpp:797-798` |
| An io-mode RX sample rate of 28 MHz/4 ≈ 7 MHz, so a ceiling near 1.75-2.3 Mbaud | **inference** from `md6_joystick_connector_x2.vhd:106-109`, corroborated by `src/transport_uart.asm`'s own "maximum 1958400, good results at 921600" |
| Joystick bits sample reliably in io mode | **inference** — the UART RX line is the same latched signal, and the joy-port UART demonstrably works at 921600. Strong, not measured |
| That any of this works | **unknowable without hardware.** No run of any kind |

### 8.11 What would falsify this

1. **A term missed in the mux.** The kill-shot rests on two signals having one assignment each and
   two uses between them. A board revision wiring `i_JOY_*` or a UART RX differently changes the
   analysis for that revision — `_issue2` and `_issue5` are unread.
2. ~~**The RX engine not being clocked while the debuggee runs.**~~ **CHECKED 2026-08-12 AND IT IS
   NOT A FALSIFIER.** The port map was read as this item asks: `i_CLK => i_CLK_28` (the core clock, a
   top-level pin), `i_reset => reset` where `reset <= i_RESET`, and `i_reset_hard => '0'`, a hardwired
   constant (`zxnext.vhd:3363`, `:3366-3367`, `:1730`). Neither the `uart` entity nor `uart_rx`/
   `uart_tx` has a clock-enable port at all, and `uart_rx`'s state machine free-runs on every clock
   edge, forced to `S_PAUSE` only by `i_reset` or the frame register's own bit 7
   (`serial/uart.vhd:38-42`, `serial/uart_rx.vhd:219-224`) — and bit 7 is ours to write. So the
   receiver is running whatever the debuggee does, short of resetting the machine, which is state 7
   of the HOWTO rather than a falsifier.
3. **§8.4 being optimistic on silicon** — a free connector reading garbage in io mode makes the trade
   much worse than the table says.
4. **A NextZXOS-runtime fact**, per §8.9. This is the failure mode with precedent in this repository.
