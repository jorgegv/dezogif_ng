;===========================================================================
; message.asm
;
; Sending and receiving of complete messages.
; Receiving:
;  Once the first byte has been detected the other operation is stopped
;  and the complete message is received in 'receive_message'.
;  Once all bytes have been received the subroutine returns.
; Sending:
;  The 'send_message' subroutine will send all bytes and only return after
;  the last sent byte.
;===========================================================================



;===========================================================================
; Constants
;===========================================================================

; Each sent message has to start with this byte.
; The ZX Next transmit a lot of zeroes if the joy port is not configured.
; Therefore this byte is required to recognize when a message starts.
;
; WHETHER it is emitted is the transport's decision, not this file's: it is
; required over the joy-port serial link and must be absent over a socket. The
; two places below therefore invoke TRANSPORT_MESSAGE_START rather than writing
; the byte. The constant stays here because it is a property of the protocol
; extension, and the serial transport's macro is its only user.
MESSAGE_START_BYTE:	equ 0xA5


;===========================================================================
; Structs.
;===========================================================================

; CMD_SET_REG
    STRUCT PAYLOAD_SET_REG
register_number	defb
register_value	defw
    ENDS

; CMD_ADD_BREAKPOINT
    STRUCT PAYLOAD_ADD_BREAKPOINT
bp_address	defw
    ENDS

; CMD_REMOVE_BREAKPOINT
    STRUCT PAYLOAD_REMOVE_BREAKPOINT
bp_id	defw
    ENDS

; CMD_CONTINUE
    STRUCT PAYLOAD_CONTINUE
bp1_enable	defb
bp1_address	defw
bp2_enable	defb
bp2_address	defw
alternate_command	defb
range_start	defw
range_end	defw
    ENDS

; CMD_READ_MEM
    STRUCT PAYLOAD_READ_MEM
reserved	defb
mem_start	defw
mem_size	defw
    ENDS

; CMD_WRITE_MEM
    STRUCT PAYLOAD_WRITE_MEM
reserved	defb
mem_start	defw
    ENDS

; CMD_SET_SLOT
    STRUCT PAYLOAD_SET_SLOT
slot	defb
bank	defb
    ENDS

; CMD_EXEC_ASM
    STRUCT PAYLOAD_EXEC_ASM
context	defb
code	defs 100
end		defb	; For the RET
    ENDS



;===========================================================================
; Starts the command loop. I.e. backups all registers.
; Interpretes the last received message.
; Stays in command loop waiting for the next message until
; receiving a CONTINUE message.
; Changes:
;  -, At the end the registers are restored.
;===========================================================================
cmd_loop:
    ; Whatever was being written is finished: a command's response returns
    ; here, and so does an NTF_PAUSE, via mf.asm's and breakpoints.asm's
    ; `jp cmd_loop`. Nothing is pending on the first entry from main_loop.
    TRANSPORT_END_MESSAGE
    ; Wait on next command
    call transport_wait_rx
    call cmd_one
    jr cmd_loop


;===========================================================================
; Receives ONE command and executes it. cmd_loop's body, and also what
; mf_nmi_button_pressed runs on a poll break, so that the command which woke
; the stub is answered before the NTF_PAUSE goes out (issue #48).
;
; `jp cmd_call` rather than `call`, so a handler's `ret` returns to whoever
; called this — and the stack holds exactly one return address while a
; handler runs, as it did when cmd_loop called cmd_call itself. That depth WAS
; load-bearing: cmd_loopback discards it with a `pop af`. It is not since
; main_loop.continue sets SP itself — the poll path runs a handler through
; cmd_one_ended with TWO return addresses above it, and that pop left main_loop
; running 2 bytes high (review of #48). See main.asm's main_loop.continue.
;===========================================================================
cmd_one:
    ; Receive length sequence number and command
    ld hl,receive_buffer
    ld de,receive_buffer.payload-receive_buffer
    call receive_bytes
    ;ld a,BLUE
    ;out (BORDER),a
    ; Handle command
    jp cmd_call


; The same, with the response's message finished before returning, so that
; whatever is written next starts a message of its own. A separate entry
; because the macro is the transport's and mf.asm is assembled before it.
cmd_one_ended:
    call cmd_one
    TRANSPORT_END_MESSAGE
    ret


/*
;===========================================================================
; Executes available commands and leaves the loop as soon as no commands
; are available anymore.
; Immediately returns if no message is available.
;===========================================================================
execute_cmds_loop:
    call transport_byte_available
    ret z
.loop:
    ; Receive length sequence number and command
    ld hl,receive_buffer
    ld de,receive_buffer.payload-receive_buffer
    call receive_bytes
    ;ld a,BLUE
    ;out (BORDER),a
    ; Handle command
    call cmd_call

    ; Check for some time to see if another command is available
    ld de,256*200
.wait:
    push de
    call transport_byte_available
    pop de
    jr nz,.loop
    dec de
    ld a,d
    or e
    jr nz,.wait
    ret
*/


;===========================================================================
; Receives a number of bytes from the transport.
; The received bytes are written at HL.
; Parameter:
;  HL = pointer to the buffer to write to.
;  DE = number of bytes to receive.
; Returns:
;  -
; Changes:
;  A, HL, DE, BC
;===========================================================================
receive_bytes:
.loop:
    push de
    ; Get byte
    call transport_read_byte
    ; Store
    ldi (hl),a
    ;out (BORDER),a
    pop de
    dec de
    ld a,e
    or d
    jr nz,.loop
    ret

/*
;===========================================================================
; Once the first byte has been detected this function should be called.
; The subroutine does not return before all bytes of the message have been
; received.
; Returns:
;  receive_buffer contains the received message. The first 2 bytes of
;  receive_buffer contain the length.
; Changes:
;  A, HL, DE, BC
;===========================================================================
receive_message:
    ld hl,receive_buffer
    ; Receive the length, 2 bytes:
    ; Get first byte
    call transport_read_byte
    ; Store
    ldi (hl),a
    ; Get second byte
    call transport_read_byte
    ; Store
    ldi (hl),a

    ; Receive the rest
    ld de,(receive_buffer.length)
.loop:
    ; Check if all bytes received
    ld a,e
    or d
    ret z	; all bytes received
    ; Get next byte
    call transport_read_byte
    ; Store
    ldi (hl),a
    ; Next
    dec de
    jr .loop
*/

/*
;===========================================================================
; Once the first byte has been detected this function should be called.
; The subroutine does not return before all bytes of the message have been
; received.
; Parameter:
;  HL = Pointer to the message to send. The 2 fist bytes of the message are
;  the length.
; Returns:
;  -
; Changes:
;  A, HL, BC
;===========================================================================
send_message:
    ; Get length
    ; First length byte
    ldi a,(hl)
    ld e,a
    ; Write to the transport
    call transport_write_byte
    ; Second length byte
    ldi a,(hl)
    ld d,a
    ; Write to the transport
    call transport_write_byte

    ; DE contains the length
.loop:
    ld a,e
    or d
    ret z		; Return if all bytes are sent

    ; Get next byte
    ldi a,(hl)
    ; Write to the transport
    call transport_write_byte
    ; Next
    dec de
    jr .loop
*/


;===========================================================================
; Sends the length and the sequence number.
; The sequence number is taken directly from the receive_buffer.
; Important: Use only for lengths up to 65536.
; Parameter:
;  DE = Length (including the seq no, everything after the length)
; Returns:
;  -
; Changes:
;  A, DE, BC, HL=0
;===========================================================================
send_length_and_seqno:
    ; Store Length MSB=0
    ld hl,0
    ; jp send_4bytes_length_and_seqno
    ; Flow through

;===========================================================================
; Sends a 4 bytes length and the sequence number.
; The sequence number is taken directly from the receive_buffer.
; Important: Use only for lengths up to 65536.
; Parameter:
;  HL/DE = Length (including the seq no). HL=MSB, DE=LSB
; Returns:
;  -
; Changes:
;  A, DE, BC
;===========================================================================
send_4bytes_length_and_seqno:
    ; Write first byte to recognize message
    TRANSPORT_MESSAGE_START
    ; First length byte
    ld a,e
    ; Write to the transport
    call transport_write_byte
    ; Second length byte
    ld a,d
    ; Write to the transport
    call transport_write_byte
    ; Third length byte
    ld a,l
    ; Write to the transport
    call transport_write_byte
    ; Fourth length byte
    ld a,h
    ; Write to the transport
    call transport_write_byte
    ; Sequence number
    ld a,(receive_buffer.seq_no)
    jp transport_write_byte


;===========================================================================
; Sends a NTF_PAUSE notification
; Parameter:
;  D = break reason:
;	  0 = no reason (e.g. a step-over)
;	  1 = manual break
;	  2 = breakpoint hit
; HL = breakpoint address that was hit (if D!=0).
; Note: The breakpoint address is a 64k address. The routine will look up
; the right bank by itself and send a long address.
; Returns:
;  -
; Changes:
;  A, E, BC
;
; .keep_state is the same notification WITHOUT the prgm_state write, for the
; manual-break path in mf.asm (issue #48). That path sets PRGM_STOPPED itself
; before nmi_return, and on a poll break it then runs the waking command BEFORE
; notifying. If that command is CMD_INIT — a client re-attaching to a running
; debuggee — it leaves PRGM_LOADING, and writing STOPPED over it here would
; make the next CMD_CONTINUE skip its "loading finished" branch: the border
; colour never restored, the flashing border cmd_init enabled never disabled.
; The old order (notify, then the command) kept LOADING; this keeps it too.
;===========================================================================
send_ntf_pause:
    ; LOGPOINT [CMD] send_ntf_pause: reason=${D}, breakpoint=${HL:hex}h (${HL})
    ; Change main state
    ld a,PRGM_STOPPED
    ld (prgm_state),a
.keep_state:
    ; Write first byte to recognize message
    TRANSPORT_MESSAGE_START
    ; First length byte
    ld a,7
    call transport_write_byte
    ; Rest of length + seqno=0
    xor a
    ld e,4
.loop:
    call transport_write_byte
    dec e
    jr nz,.loop
    ; NTF_PAUSE id
    ld a,1	; NTF_PAUSE
    call transport_write_byte
    ; Breakpoint reason
    ld a,d
    call transport_write_byte
    ; Breakpoint
    ld a,l
    call transport_write_byte
    ld a,h
    call transport_write_byte
    ; Bank — the DEBUGGEE'S, which for slot 7 is not what the MMU says (issue
    ; #47). While the debugger runs, MMU slot 7 holds MAIN_BANK, the bank it
    ; executes from, so reading it live reported 0x5F (94+1) for every stop at
    ; 0xE000 and up. The debuggee's slot-7 bank is in slot_backup.slot7, put
    ; there by dbg_enter on a breakpoint and by .break_into_debuggee on an NMI
    ; — the same byte cmd_get_registers reports slot 7 from. Slots 0-6 hold the
    ; debuggee's banks while the debugger is stopped, so they stay live.
    cp HIGH MAIN_ADDR	; A is still H. NC = slot 7
    ld a,(slot_backup.slot7)	; LD does not disturb the carry
    jr nc,.bank
    ld a,h
    rlca : rlca : rlca ; Get slot
    and 0111b
    add REG_MMU
    call read_tbblue_reg
.bank:
    inc a	; bank+1
    call transport_write_byte
    ; Empty reason string
    xor a
    jp transport_write_byte
