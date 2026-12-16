@ M8 2.014, ARMv5TE. Two formerly diagnostic command handlers.
@ GUI calling convention and dialog layout from m8_infoeviso.s (gasdevmco).
@ MIT notice in notices/leica-m8-firmware.txt.
.syntax unified
.arm
.text
.equ BASE,0x2683c
.equ SETTINGS,0xd4230
.equ MODE,0x1531fc        @ ldimg's unused file-name area, as in the AWB build
.equ TAP,4
.equ ONCE,8
.equ MARK,0x57420000
.equ RAW,0x51524157
.equ PREF,0x6a           @ profile zero's two trailing padding bytes
.equ TAG,0xa8b0
.equ TITLE,0x3ffff
.equ GREY,0x394b2
.equ WHITE,0x4ffff
.macro call addr
    mov lr,pc
    ldr pc,=\addr
.endm
.macro addr reg, label
    ldr \reg,=(BASE+\label-start)
.endm

start:
    mov r0,#0
    bx lr

@ Called only after the original CRC comparison has succeeded.
restore:
    ldr r1,=MODE
    mov r2,#0
    str r2,[r1,#TAP]
    str r2,[r1,#ONCE]
    ldr r3,[r5,#8]
    cmp r3,#12
    ldreq r3,[r5,#16]
    cmpeq r3,#0x1fc
    bne restored
    ldrh r3,[r5,#PREF]
    ldr ip,=TAG
    sub r3,r3,ip
    cmp r3,#1
    cmpne r3,#2
    ldreq r2,=MARK
    orreq r2,r2,r3
restored:
    str r2,[r1]
    ldr pc,=0x21894

@ Reset or corrupt settings. Keep non-Atelier data intact.
reset:
    push {r1,ip}
    strh r3,[r0]         @ displaced 21758, r3 == 0
    ldr ip,=MODE
    str r3,[ip]
    str r3,[ip,#TAP]
    str r3,[ip,#ONCE]
    ldrh r1,[r0,#PREF]
    ldr ip,=TAG
    sub r1,r1,ip
    cmp r1,#1
    cmpne r1,#2
    strheq r3,[r0,#PREF]
    pop {r1,ip}
    bx lr

@ Z set means blank or a tag written by this build. Never overwrite
@ an unidentified value. Only SET on the Auto WB dialog saves a preference.
available:
    ldr ip,=SETTINGS
    ldr ip,[ip]
    cmp ip,#0
    beq invalid
    ldrh r2,[ip,#PREF]
    cmp r2,#0
    bxeq lr
    ldr r3,=0xffff
    cmp r2,r3
    bxeq lr
    ldr r3,=TAG
    sub r2,r2,r3
    cmp r2,#1
    cmpne r2,#2
    bx lr
invalid:
    cmp ip,#1
    bx lr
save:
    str r3,[r2]           @ displaced 2bbac
    push {r3,lr}
    mov lr,pc
    b available
    pop {r3,lr}
    ldrne pc,=0x2bbb0
    cmp r3,#0
    andne r3,r3,#3
    ldrne r2,=TAG
    orrne r3,r3,r2
    strh r3,[ip,#PREF]
    ldr pc,=0x2bbb0
scope:
    push {r1,lr}
    mov lr,pc
    b available
    pop {r1,lr}
    ldreq r2,=(BASE+remember-start)
    ldrne r2,=0x2bd93     @ original "Until restart"
    bx lr
remember: .asciz "Remembered"
    .align 2

@ Capture task. Only substitute the mode for one regular JPG Fine job.
@ This replaces LDRH LR,[R1,#0x2c]. The rest of Leica's mode dispatch
@ still runs, including normal RAW scheduling. No change to profile memory.
capture:
    mov ip,lr
    ldrh lr,[r1,#0x2c]
    push {r0-r2}
    ldr r0,=MODE
    ldr r2,[r0,#ONCE]
    mov r1,#0
    str r1,[r0,#TAP]
    str r1,[r0,#ONCE]
    ldr r1,=RAW
    cmp r2,r1
    cmpeq lr,#1
    ldreq r1,=SETTINGS
    ldreq r1,[r1]
    ldrheq r2,[r1,#2]
    ldreq r1,=0xffff
    cmpeq r2,r1
    moveq lr,#5
    pop {r0-r2}
    bx ip

@ Bulk transfer. Use quarter units only at the start of a file,
@ then go back to Leica's normal larger transfers. Keep wrap/finish paths.
early:
    ldr r3,[r7,sl]
    ldr r3,[r3,#0x1c]    @ total produced
    cmp r3,r1            @ all still pending, no bytes written yet
    moveq r3,#0x83000
    movne r3,#0x20c000
    lsreq r2,r2,#19
    lsrne r2,r2,#21
    ldr pc,=0x3d828
timer:
    addr r2,vt
    cmp r3,r2
    ldreq pc,=0x2c62c    @ existing EV timer's close and hidden guards
    ldr pc,=0x43b64
key:
    and r1,r1,#255
    cmp r1,#'m'
    ldreq r2,=MODE
    moveq r1,#0
    streq r1,[r2,#ONCE]
    ldr pc,=0x2c5f8
brand:
    ldr r3,=MODE
    ldr r2,[r3,#ONCE]
    ldr ip,=RAW
    cmp r2,ip
    ldreq r2,=(BASE+indicator-start)
    ldrne r2,=0x2b3e1
    bx lr
    .ltorg
first_end:

.org 0x29180-BASE
sd_stub:
    mov r0,#0
    bx lr
@ Shooting-mode Up, after existing input routing. Never change the dial.
quick:
    push {r0,r1}
    add r3,r4,#0x25400
    ldrb r2,[r3,#0xb0]
    ldrb r1,[r3,#0x8d]
    orrs r2,r2,r1
    bne leave
    add r0,r3,#0xa0
    call 0x403f0
    cmp r0,#0
    beq leave
    ldr r0,=SETTINGS
    ldr r0,[r0]
    cmp r0,#0
    beq leave
    ldrh r1,[r0,#2]
    ldr r2,=0xffff
    cmp r1,r2
    bne leave
    ldrh r1,[r0]
    cmp r1,#4
    bhi leave
    mov r2,#80
    mla r3,r1,r2,r0
    ldrh r1,[r3,#0x48]
    cmp r1,#1
    bne leave
    call 0xb4764          @ same millisecond clock as Leica's GUI timer
    ldr r3,=MODE
    ldr r2,[r3,#TAP]
    str r0,[r3,#TAP]
    cmp r2,#0
    beq leave
    sub r0,r0,r2
    cmp r0,#64
    blo leave
    cmp r0,#448
    bhi leave
    mov r0,#0
    str r0,[r3,#TAP]
    ldr r1,[r3,#ONCE]
    ldr r2,=RAW
    cmp r1,r2
    movne r0,r2
    str r0,[r3,#ONCE]
    add r0,r4,#0x6f00
    add r0,r0,#0x6c
    mov r1,#1
    call 0x58fe8
    add r3,r4,#0x25400
    mov r2,#1
    strb r2,[r3,#0x8f]
    add r0,r4,#0x6f00
    add r0,r0,#0x6c
    mov r3,#0
    strb r3,[r0,#0x99]
    add r5,r0,#0x138
    addr r1,vt
    str r1,[r5]
    mov r0,r5
    mov r1,#1
    call 0x40360
    add r0,r5,#0x60
    mov r3,#0
    sub sp,sp,#16
    str r3,[sp]
    str r3,[sp,#4]
    str r3,[sp,#8]
    ldr r1,=0x271e
    mov r2,#896
    mov r3,#1
    call 0x8bd10
    add sp,sp,#16
leave:
    pop {r0,r1}
    ldr pc,=0x44f8c
vt:
    .word 0xCD34C,0xCD354,0xCD35C,0xCD364,0x9A8D0,0xD1E6C,0xD1EB4,0x9A47C
    .word 0xCD36C,0x605AC,0x9A8F0,BASE+key-start,0x9ACD8,0x9AD68,0x9AD6C,0x40360
    .word 0xCD370,0xCD374,BASE+blank-start,BASE+paint-start,0,0
blank:
    bx lr
paint:
    push {r4,lr}
    mov r0,#13
    mov r1,#83
    mov r2,#4
    mov r3,#64
    ldr ip,=0xe022
    call 0x2b340
    ldr r3,=MODE
    ldr r4,[r3,#ONCE]
    cmp r4,#0
    adreq r2,off
    adrne r2,on
    mov r0,#27
    mov r1,#84
    ldr r3,=WHITE
    call 0x2ac64
    cmp r4,#0
    adreq r2,normal
    adrne r2,armed
    mov r0,#27
    mov r1,#121
    ldr r3,=GREY
    call 0x2ac64
    pop {r4,pc}
off: .asciz "Quick RAW off"
on: .asciz "JPG Fine + RAW"
normal: .asciz "JPG Fine"
armed: .asciz "Next shot only    MENU Cancel"
indicator: .asciz "RAW next"
.align 2
.ltorg
second_end:
