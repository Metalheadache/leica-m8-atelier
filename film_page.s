@ M8 Atelier film selector for the Tungsten build, ARMv5TE.
@ Adapted from m8_infostats.s, Copyright (c) 2026 gasdevmco.
@ MIT license in notices/leica-m8-firmware.txt. Reuses the stats page,
@ stock GUI lifecycle, text helpers and debug command entry stubs.
@ Dialog+0xb0 belongs to the statistics data buffer. Before stats is
@ entered, one tagged word holds the cursor. Never use it on stats.
    .equ SETTINGS, 0xD4230
    .equ COPY_PROFILE, 0x21C24
    .equ SET_INDEX, 0x219D4
    .equ NOTIFY, 0x35208
    .equ P_APP, 0xD4220
    .equ CURSOR, 0xB0
    .equ TAG, 0x41544C00
    .equ RED, 0xE022
    .syntax unified
    .arm
    .text

    .equ BASE,       0x0002ABD0     @ load address of `stub` (for the method table)
    .equ MENU,       0x6F6C         @ camInfoMenu inside the application object
    .equ DIALOG,     0x138          @ BodyDebugDataDialog inside camInfoMenu
    .equ DLG_VT,     0x000ED1B8     @ the dialog's own method table
    .equ DLG_KEY,    0x00061868     @ the dialog's own key method (SET = close)
    .equ SHOW_PAGE,  0x00058FE8
    .equ SHOW,       0x00040360
    .equ RETURN,     0x00044F8C     @ application key handler epilogue
    .equ FILL,       0x00098A40     @ (x, y, w, h, [sp] colour565)
    .equ TEXT,       0x000996EC     @ (x, y, w, h, [sp] str, [sp+4] colour565, [sp+8] font)
    .equ TWIDTH,     0x00099C0C     @ (str, font) -> width + 1
    .equ SPRINTF,    0x000B94EC
    .equ BODY_DATA,  0x0003E238     @ (body link, dest) -> 0 = ok
    .equ P_CTX2,     0x000D421C
    .equ F3,         0x30000        @ font 3 (FONT1, 17 px) << 16
    .equ F4,         0x40000        @ font 4 (FONT2, 21 px) << 16
    .equ WHITE,      0xFFFF
    .equ GREY,       0x94B2         @ (150, 150, 150)
    .equ FOOT,       0x6B6D         @ (110, 110, 110)
    .equ BAR,        0x2945         @ (40, 40, 40)

.macro fcall addr                   @ call a firmware routine without a relocation
    mov     lr, pc                  @ pc reads as this + 8 = the instruction after the ldr
    ldr     pc, =\addr
.endm
.macro la reg, label                 @ absolute address of a label here (adr cannot reach)
    ldr     \reg, =(BASE + \label - stub)
.endm
.macro lcall label                  @ call a local routine
    mov     lr, pc
    b       \label
.endm

stub:
    mov     r0, #0
    bx      lr

info_open:                          @ r4 = GUI application
    add     r0, r4, #(MENU & 0xFF00)
    add     r0, r0, #(MENU & 0x00FF)
    mov     r1, #1
    fcall   SHOW_PAGE               @ show camInfoMenu, as 0x44F78
    add     r3, r4, #0x25400
    mov     r2, #1
    strb    r2, [r3, #0x8F]         @ app+0x2548F = 1, as 0x44F88
    add     r0, r4, #(MENU & 0xFF00)
    add     r0, r0, #(MENU & 0x00FF)
    mov     r3, #0
    strb    r3, [r0, #0x99]         @ menu+0x99 = 0, as 0x65630
    add     r0, r0, #DIALOG
    mov     r5, r0
    lcall   current
    ldr     r2, =TAG
    orr     r2, r2, r0
    mov     r0, r5
    str     r2, [r0, #CURSOR]
    la      r1, vt_film
    str     r1, [r0]                @ the dialog paints and handles keys with our methods
    mov     r1, #1
    fcall   SHOW                    @ show it, as 0x6567C
    ldr     pc, =RETURN

on_key:                             @ (this, key)
    and     r1, r1, #0xFF
    cmp     r1, #'i'
    cmpne   r1, #'m'
    cmpne   r1, #'s'
    bxne    lr                      @ other keys: ignored
close:
    ldr     r2, =DLG_VT             @ INFO or SET: close with the dialog's own methods
    str     r2, [r0]
    mov     r1, #'s'
    ldr     pc, =DLG_KEY

@ ---- helpers
text:                               @ (x, y, str, colour | font << 16), box to the right edge
    push    {r4, lr}
    sub     sp, sp, #16
    str     r2, [sp]
    mov     r4, r3, lsr #16
    str     r4, [sp, #8]
    mov     r3, r3, lsl #16
    mov     r3, r3, lsr #16
    str     r3, [sp, #4]
    rsb     r2, r0, #320
    mov     r3, #30
    fcall   TEXT
    add     sp, sp, #16
    pop     {r4, pc}

text_r:                             @ as text, but r0 = right edge
    push    {r4-r7, lr}
    mov     r4, r0
    mov     r5, r1
    mov     r6, r2
    mov     r7, r3
    mov     r0, r2
    mov     r1, r3, lsr #16
    fcall   TWIDTH
    sub     r0, r4, r0
    mov     r1, r5
    mov     r2, r6
    mov     r3, r7
    lcall   text
    pop     {r4-r7, pc}

@ ---- title bar (+0x48): bar, title, footer
title:                              @ (this)
    push    {lr}
    sub     sp, sp, #4
    ldr     ip, =BAR
    str     ip, [sp]
    mov     r0, #0
    mov     r1, #0
    mov     r2, #320
    mov     r3, #25
    fcall   FILL
    add     sp, sp, #4
    mov     r0, #8
    mov     r1, #4
    adr     r2, s_title
    ldr     r3, =(WHITE | F3)
    lcall   text
    mov     r0, #8
    mov     r1, #218
    la      r2, s_foot
    ldr     r3, =(FOOT | F3)
    lcall   text
    pop     {pc}

@ ---- content (+0x4C)
stats_paint:                        @ (this)
    push    {r4-r6, lr}
    sub     sp, sp, #48
    mov     r4, r0
    ldr     r0, =P_CTX2
    ldr     r0, [r0]
    add     r0, r0, #0x5000
    add     r0, r0, #0xC0
    add     r1, r4, #0xB0
    fcall   BODY_DATA               @ command 0x33, as 0x60FC0
    cmp     r0, #0
    beq     1f
    mov     r0, #8
    mov     r1, #100
    la      r2, s_nodata
    ldr     r3, =(WHITE | F4)
    lcall   text
    b       4f
1:  adr     r6, rows                @ {label, format, field offset | type << 16} x 4
    mov     r5, #40
2:  ldr     r2, [r6]
    add     r2, r6, r2              @ label (offset from the row)
    mov     r0, #12
    mov     r1, r5
    ldr     r3, =(GREY | F3)
    lcall   text
    ldr     r3, [r6, #8]
    mov     r2, r3, lsl #16
    mov     r2, r2, lsr #16
    add     r2, r4, r2              @ field address
    tst     r3, #0x10000
    ldreq   r2, [r2]                @ type 0: u32, 1: byte
    ldrbne  r2, [r2]
    tst     r3, #0x20000            @ type 2: battery name
    beq     3f
    cmp     r2, #4
    movhi   r2, #5
    adr     r1, batt
    ldr     r2, [r1, r2, lsl #2]
    add     r2, r1, r2              @ table holds offsets from `batt`
3:  ldr     r1, [r6, #4]
    add     r1, r6, r1              @ format (offset from the row)
    mov     r0, sp
    fcall   SPRINTF
    mov     r0, #308
    sub     r1, r5, #2
    mov     r2, sp
    ldr     r3, =(WHITE | F4)
    lcall   text_r
    add     r6, r6, #12
    add     r5, r5, #34
    cmp     r5, #(40 + 4 * 34)
    blo     2b
    mov     r0, #12                 @ firmware row
    mov     r1, r5
    la      r2, s_fw
    ldr     r3, =(GREY | F3)
    lcall   text
    mov     r0, #308
    sub     r1, r5, #2
    adr     r2, s_fwv
    ldr     r3, =(WHITE | F4)
    lcall   text_r
4:  add     sp, sp, #48
    pop     {r4-r6, pc}

@ ---- data
    .align  2
rows:
    .word   s_shots - rows,      s_fmt_d - rows,  0x000E4     @ NumExposures (u32), as 0x61680
    .word   s_batt - (rows+12),  s_fmt_s - (rows+12), 0x200C8 @ battery state (byte), as 0x612D4
    .word   s_temp - (rows+24),  s_fmt_t - (rows+24), 0x000C4 @ temperature "normal", as 0x6124C
    .word   s_lens - (rows+36),  s_fmt_d - (rows+36), 0x100DD @ lens code (byte), as 0x615D8
batt:
    .word   b0 - batt, b1 - batt, b2 - batt, b3 - batt, b4 - batt, b5 - batt

vt_stats:                           @ copy of 0xED1B8 with title / content / keys replaced
    .word   0xCD34C, 0xCD354, 0xCD35C, 0xCD364, 0x9A8D0, 0xD1E6C, 0xD1EB4, 0x9A47C
    .word   0xCD36C, 0x605AC, 0x9A8F0, BASE + (on_key - stub), 0x9ACD8, 0x9AD68, 0x9AD6C, 0x40360
    .word   0xCD370, 0xCD374, BASE + (title - stub), BASE + (stats_paint - stub), 0, 0

s_title:  .asciz "Camera stats"
s_foot:   .asciz "INFO / SET: close"
s_nodata: .asciz "Body data unavailable"
s_shots:  .asciz "Shots taken"
s_batt:   .asciz "Battery"
s_temp:   .asciz "Temperature"
s_lens:   .asciz "Lens code"
s_fw:     .asciz "Firmware"
s_fwv:    .asciz "2.014 Atelier"
s_fmt_d:  .asciz "%d"
s_fmt_s:  .asciz "%s"
s_fmt_t:  .asciz "%d \302\260C"
b0:       .asciz "Empty"
b1:       .asciz "Almost empty"
b2:       .asciz "Half"
b3:       .asciz "Almost full"
b4:       .asciz "Full"
b5:       .asciz "Unknown"
    .align  2
    .ltorg

@ Return 0..3 for an exact match, 4 for custom, 5 DNG, 6 unavailable.
@ r1 returns settings, r2 returns index for a valid JPG capture mode.
current:
    ldr     r1, =SETTINGS
    ldr     r1, [r1]
    mov     r0, #6
    cmp     r1, #0
    bxeq    lr
    ldrh    r2, [r1, #2]
    ldr     r3, =0xffff
    cmp     r2, r3
    bxne    lr
    ldrh    r2, [r1]
    cmp     r2, #4
    bxhi    lr
    mov     r3, #0x50
    mla     ip, r2, r3, r1
    add     ip, ip, #0x1c
    ldrh    r3, [ip, #0x2c]
    cmp     r3, #5
    bxhi    lr
    cmp     r3, #0
    moveq   r0, #5
    bxeq    lr
    ldrh    r0, [ip, #0x1a]
    ldrh    r3, [ip, #8]
    orr     r0, r0, r3, lsl #8
    ldrh    r3, [ip, #6]
    orr     ip, r0, r3, lsl #16
    adr     r3, recipes
    mov     r0, #0
1:  push    {r1}
    ldr     r1, [r3, r0, lsl #2]
    cmp     r1, ip
    pop     {r1}
    bxeq    lr
    add     r0, r0, #1
    cmp     r0, #4
    blo     1b
    bx      lr
recipes:                            @ byte order = menu colour, saturation, contrast, pad
    .byte   0,2,2,0, 2,2,2,0, 1,2,2,0, 0,0,3,0
    .ltorg

    .org    0x2B0E0 - BASE
stub2:
    mov     r0, #0
    bx      lr

film_key:
    and     r1, r1, #255
    cmp     r1, #'m'
    beq     close
    cmp     r1, #'i'
    beq     show_stats
    ldr     r2, [r0, #CURSOR]
    ldr     r3, =TAG
    sub     r2, r2, r3
    cmp     r1, #'s'
    beq     commit
    cmp     r2, #4
    bxhi    lr
    cmp     r1, #'w'
    cmpne   r1, #'d'
    cmpne   r1, #'r'
    beq     next
    cmp     r1, #'c'
    cmpne   r1, #'u'
    cmpne   r1, #'l'
    bxne    lr
    sub     r2, r2, #1
    b       select
next:
    cmp     r2, #4
    moveq   r2, #0
    addne   r2, r2, #1
select:
    and     r2, r2, #3
    orr     r2, r2, r3
    str     r2, [r0, #CURSOR]
    ldr     r3, [r0]
    ldr     pc, [r3, #0x1c]
show_stats:
    la      r3, vt_stats
    str     r3, [r0]
    ldr     pc, [r3, #0x1c]

@ Apply only on explicit SET. Work in scratch profile 4, never edit 0..3.
commit:
    cmp     r2, #3
    bhi     close
    push    {r4-r6, lr}
    mov     r4, r0
    mov     r5, r2
    ldr     r3, [r4, #0x20]
    tst     r3, #4                  @ hidden dialog
    bne     done
    ldr     r3, =P_APP
    ldr     r3, [r3]
    add     r3, r3, #0x25400
    ldrb    r0, [r3, #0x8d]         @ shutter fully pressed
    ldrb    r1, [r3, #0x8c]         @ meter key
    orrs    r0, r0, r1
    bne     done
    lcall   current
    cmp     r0, #4
    bhi     done
    cmp     r0, r5
    beq     done
    mov     r6, r1
    cmp     r2, #4
    beq     store
    mov     r0, r6
    mov     r1, #4                  @ dest = working, source = r2
    fcall   COPY_PROFILE
    cmp     r0, #0
    bne     done
store:
    add     r0, r6, #0x15c          @ 0x1c + 4 * 0x50
    la      r1, recipes
    add     r1, r1, r5, lsl #2
    ldrb    r2, [r1]
    strh    r2, [r0, #0x1a]
    ldrb    r2, [r1, #1]
    strh    r2, [r0, #8]
    ldrb    r2, [r1, #2]
    strh    r2, [r0, #6]
    mov     r0, r6
    mov     r1, #4
    fcall   SET_INDEX
    ldr     r0, =P_CTX2
    ldr     r0, [r0]
    ldr     r1, =P_APP
    ldr     r1, [r1]
    fcall   NOTIFY
done:
    mov     r0, r4
    pop     {r4-r6, lr}
    b       close

vt_film:
    .word   0xCD34C, 0xCD354, 0xCD35C, 0xCD364, 0x9A8D0, 0xD1E6C, 0xD1EB4, 0x9A47C
    .word   0xCD36C, 0x605AC, 0x9A8F0, BASE + (film_key - stub), 0x9ACD8, 0x9AD68, 0x9AD6C, 0x40360
    .word   0xCD370, 0xCD374, BASE + (film_title - stub), BASE + (film_paint - stub), 0, 0
    .ltorg

    .org    0x2B338 - BASE
stub3:
    mov     r0, #0
    bx      lr

fill:
    push    {ip, lr}
    fcall   FILL
    pop     {ip, pc}

film_title:
    push    {r4, lr}
    ldr     r4, [r0, #CURSOR]
    ldr     r2, =TAG
    sub     r4, r4, r2
    mov     r0, #0
    mov     r1, #0
    mov     r2, #320
    mov     r3, #31
    ldr     ip, =BAR
    lcall   fill
    mov     r0, #11
    mov     r1, #6
    la      r2, heading
    ldr     r3, =(WHITE | F3)
    lcall   text
    mov     r0, #308
    mov     r1, #6
    la      r2, brand
    ldr     r3, =(GREY | F3)
    lcall   text_r
    mov     r0, #11
    mov     r1, #215
    la      r2, hint
    cmp     r4, #4
    ldreq   r2, =(BASE + custom - stub)
    ldrhi   r2, =(BASE + blocked - stub)
    ldr     r3, =(GREY | F3)
    lcall   text
    pop     {r4, pc}
heading: .asciz "Film presets"
brand:   .asciz "M8 ATELIER"
hint:    .asciz "SET Apply    MENU Exit    INFO Stats"
custom:  .asciz "Custom    Dial to select    INFO Stats"
blocked: .asciz "MENU Exit                  INFO Stats"
    .align 2
    .ltorg

    .org    0x2B4B0 - BASE
stub4:
    mov     r0, #0
    bx      lr

film_paint:
    push    {r4-r8, lr}
    ldr     r6, [r0, #CURSOR]
    ldr     r2, =TAG
    sub     r6, r6, r2
    lcall   current
    mov     r7, r0
    cmp     r0, #4
    bhi     unavailable
    mov     r4, #0
    mov     r5, #36
    adr     r8, labels
paint_row:
    cmp     r4, r6
    bne     plain
    mov     r0, #7
    mov     r1, r5
    mov     r2, #304
    mov     r3, #40
    ldr     ip, =BAR
    lcall   fill
    mov     r0, #7
    mov     r1, r5
    mov     r2, #4
    mov     r3, #40
    ldr     ip, =RED
    lcall   fill
plain:
    mov     r0, #21
    add     r1, r5, #8
    ldr     r2, [r8], #4
    ldr     r3, =(WHITE | F4)
    lcall   text
    mov     r0, #300
    add     r1, r5, #10
    ldr     r2, [r8], #4
    cmp     r4, r7
    ldreq   r2, =(BASE + active - stub)
    ldr     r3, =(GREY | F3)
    ldreq   r3, =(WHITE | F3)
    lcall   text_r
    add     r4, r4, #1
    add     r5, r5, #43
    cmp     r4, #4
    blo     paint_row
    pop     {r4-r8, pc}
unavailable:
    cmp     r7, #5
    ldreq   r2, =(BASE + raw - stub)
    ldrne   r2, =(BASE + locked - stub)
    mov     r0, #12
    mov     r1, #102
    ldr     r3, =(WHITE | F3)
    lcall   text
    pop     {r4-r8, pc}
labels:
    .word BASE+(classic-stub), BASE+(srgb-stub), BASE+(portrait-stub), BASE+(eci-stub)
    .word BASE+(tungsten-stub), BASE+(adobe-stub), BASE+(trix-stub), BASE+(bw-stub)
classic: .asciz "Leica Classic"
portrait:.asciz "Portrait 160"
tungsten:.asciz "Tungsten 800"
trix:    .asciz "Tri-X 400"
srgb:    .asciz "sRGB"
eci:     .asciz "ECI RGB"
adobe:   .asciz "Adobe RGB"
bw:      .asciz "B&W"
active:  .asciz "Current"
raw:     .asciz "DNG only. Choose a JPG mode."
locked:  .asciz "Film presets unavailable"
    .align  2
    .ltorg
