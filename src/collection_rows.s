@ Collection Film page, inserted after the original stats routine.
@ The original layer interpreter still paints all headings, chips and footers.
@ Key codes and dialog ABI from gasdevmco (MIT, notices/leica-m8-firmware.txt).
.org 0x2b4b8-BASE
film:
    push {r4-r8,lr}
    ldrb r4,[r0,#0xb0]
    invoke 0x2b000
    mov r5,r0
    cmp r0,#7
    moveq r0,#6
    movhi r0,#7
    bhs unavailable
    cmp r4,#5
    movhi r4,r5
    @ States 0..2 are known, custom browsing, custom idle. Add 3 if armed.
    cmp r5,#6
    movlo r0,#0
    moveq r0,#1
    cmp r4,#6
    moveq r0,#2
    ldr r1,=ONCE
    ldr r1,[r1]
    ldr r2,=RAW
    cmp r1,r2
    addeq r0,r0,#3
unavailable:
    page 0
    mov lr,pc
    b draw
    cmp r5,#6
    pophi {r4-r8,pc}
    mov r6,#0
    mov r7,#30
    ldr r8,=(BASE+strings-start)
row:
    cmp r4,r6
    bne label_row
    mov r0,#8
    mov r1,r7
    mov r2,#304
    mov r3,#28
    ldr ip,=0xdefb
    invoke 0x2b340
    mov r0,#8
    mov r1,r7
    mov r2,#4
    mov r3,#28
    ldr ip,=0xe022
    invoke 0x2b340
label_row:
    mov r0,#26
    add r1,r7,#3
    ldr r2,[r8],#4
    cmp r4,r6
    ldreq r3,=0x30000
    ldrne r3,=0x3ffff
    invoke 0x2ac64
    mov r0,#300
    add r0,r0,#2
    add r1,r7,#3
    ldr r2,[r8],#4
    ldr r3,=0x38c71
    cmp r5,r6
    ldreq r3,=0x3bdf7
    cmp r4,r6
    ldreq r3,=0x34228
    invoke 0x2ac9c
    cmp r5,r6
    bne next_row
    mov r0,#13
    add r1,r7,#10
    mov r2,#8
    mov r3,#8
    cmp r4,r6
    moveq ip,#0
    ldrne ip,=0xffff
    invoke 0x2b340
next_row:
    add r7,r7,#30
    add r6,r6,#1
    cmp r6,#6
    blo row
    pop {r4-r8,pc}
.ltorg
row_end:
.org 0x2c118-BASE
strings:
    @ Injected absolute label addresses and nul-terminated ASCII names.
