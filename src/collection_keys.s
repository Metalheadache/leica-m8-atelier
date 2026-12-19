@ Collection overlay on the Performance selector. All addresses are in the
@ previously installed Film handler. Key codes and dialog ABI from gasdevmco
@ (MIT, notices/leica-m8-firmware.txt). #6 Custom, #7 raw only, #8 unavailable.
.syntax unified
.arm
.text
.equ BASE,0x2b000
.org 0x08
blocked: mov r0,#8
.org 0x4c
raw_only: moveq r0,#7
.org 0x68
lookup: adr r3,recipes
.org 0x88
count: cmp r0,#6
.org 0xac
recipes:
    @ Filled by the builder. Bytes are menu space, contrast, saturation, pad.
    .space 24
.org 0x110
navigate:
    cmp r2,#6
    bxhi lr
    cmp r1,#'w'
    cmpne r1,#'d'
    cmpne r1,#'r'
    beq forward
    cmp r1,#'c'
    cmpne r1,#'u'
    cmpne r1,#'l'
    bxne lr
    subs r2,r2,#1
    movmi r2,#5
    b selected
forward:
    add r2,r2,#1
    cmp r2,#6
    movhs r2,#0
selected:
    @ Existing cursor store and redraw start here.
.org 0x16c
commit: cmp r2,#5
.org 0x1b0
guard: cmp r0,#6
.org 0x2a4
store_table: .word BASE+recipes-blocked+8
