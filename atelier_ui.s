@ M8 Atelier 2.014, Direction B. PXA270 ARMv5TE.
@ Existing Performance Edition event and persistence handlers stay in place.
@ Dialog ABI and addresses from gasdevmco's M8 work, MIT, notices/leica-m8-firmware.txt.
.syntax unified
.arm
.text
.equ BASE,0x29320
.equ MODE,0x1531fc
.equ ONCE,0x153204
.equ RAW,0x51524157
.macro invoke fn
    mov lr,pc
    ldr pc,=\fn
.endm
@ The packer fills each literal pair with the mask and command addresses.
.macro page number
    ldr r1,=(0xfa110000+\number)
    ldr r2,=(0xfa220000+\number)
.endm
start:
raw:
    ldr r1,=ONCE
    ldr r1,[r1]
    ldr r2,=RAW
    cmp r1,r2
    moveq r0,#1
    movne r0,#0
    page 5
    b draw
ev:
    push {r4,lr}
    invoke 0x2c040                @ active profile
    cmp r0,#0
    ldrhne r0,[r0,#0x22]
    moveq r0,#19
    cmp r0,#18
    movhi r0,#19
    pop {r4,lr}
    page 3
    b draw
iso:
    push {r4,lr}
    invoke 0x2c074                @ ISO index in dial order, including AUTO
    cmp r0,#5
    movhi r0,#6
    pop {r4,lr}
    page 4
    b draw
.ltorg
entry_end:

.org 0x2acdc-BASE
blank:
    bx lr
stats:
    push {r4-r6,lr}
    sub sp,sp,#48
    mov r4,r0
    ldr r0,=0xd421c
    ldr r0,[r0]
    add r0,r0,#0x5000
    add r0,r0,#0xc0
    add r1,r4,#0xb0
    invoke 0x3e238                @ native body link, same dialog buffer
    cmp r0,#0
    movne r5,#6
    bne stats_page
    ldrb r5,[r4,#0xc8]
    cmp r5,#4
    movhi r5,#5
stats_page:
    mov r0,r5
    page 2
    mov lr,pc
    b draw
    cmp r5,#6
    beq stats_done
    @ Format the live counter, body temperature and lens code at runtime.
    @ The remaining rows have a bounded set of label and gauge variants.
    mov r5,#34
    ldr r2,[r4,#0xe4]
    adr r1,unsigned
    mov lr,pc
    b field
    mov r5,#106
    ldr r2,[r4,#0xc4]
    adr r1,temp
    mov lr,pc
    b field
    mov r5,#142
    ldrb r2,[r4,#0xdd]
    adr r1,unsigned
    mov lr,pc
    b field
stats_done:
    add sp,sp,#48
    pop {r4-r6,pc}
field:
    mov r6,lr
    mov r0,sp
    invoke 0xb94ec
    mov r0,#308
    add r0,r0,#2
    mov r1,r5
    mov r2,sp
    ldr r3,=0x4ffff
    invoke 0x2ac9c                @ native right-aligned F4
    bx r6
unsigned: .asciz "%u"
temp: .asciz "%d \302\260C"
.align 2
.ltorg
stats_end:

.org 0x2c2fc-BASE
@ r0 = bounded state, r1 = per-state masks, r2 = packed layer groups.
@ One mask bit per group. Five bytes per command, all loads byte-aligned.
draw:
    push {r4-r8,lr}
    ldr r5,[r1,r0,lsl #2]
    mov r4,r2
    adr r7,palette
group:
    ldrb r6,[r4],#1
    cmp r6,#0
    popeq {r4-r8,pc}
    lsrs r5,r5,#1
    addcc r4,r4,r6,lsl #2
    addcc r4,r4,r6
    bcc group
command:
    ldrb r8,[r4],#1
    ldrb r0,[r4],#1
    ldrb r1,[r4],#1
    ldrb r2,[r4],#1
    ldrb r3,[r4],#1
    tst r8,#16
    addne r0,r0,#256
    and ip,r8,#15
    add ip,r7,ip,lsl #1
    ldrh ip,[ip]
    tst r8,#128
    bne label
    tst r8,#32
    addne r2,r2,#256
    push {ip,lr}
    invoke 0x98a40
    add sp,sp,#8
    b more
label:
    orr r2,r2,r3,lsl #8
    add r2,r2,#0x20000
    tst r8,#64
    orreq r3,ip,#0x30000
    orrne r3,ip,#0x40000
    invoke 0x2ac64
more:
    subs r6,r6,#1
    bne command
    b group
palette:
    .hword 0x0000,0x2124,0x39e7,0x8c71,0xbdf7,0xffff,0xdefb,0x4228,0xe022
.align 2
.ltorg
draw_end:

.org 0x2c660-BASE
film:
    push {r4,lr}
    ldrb r4,[r0,#0xb0]             @ focus
    invoke 0x2b000                 @ existing recipe detector including Tri-X fix
    cmp r0,#5
    moveq r0,#42
    movhi r0,#43
    bhs film_page
    cmp r4,#4
    movhi r4,r0
    @ Only Custom has a fifth focus value. Clamp stale cursors on other rows.
    cmp r0,#4
    beq index
    cmp r4,#3
    movhi r4,r0
index:
    add r0,r4,r0,lsl #2
    ldr r1,=ONCE
    ldr r1,[r1]
    ldr r2,=RAW
    cmp r1,r2
    addeq r0,r0,#21
film_page:
    pop {r4,lr}
    page 0
    b draw
wb:
    push {r4,lr}
    ldrb r4,[r0,#0xb0]
    ldr r1,=MODE
    ldr r1,[r1]
    ldr r2,=0x57420000
    sub r1,r1,r2
    cmp r1,#2
    movhi r1,#0
    cmp r4,#2
    movhi r4,r1
    add r4,r4,r1
    add r4,r4,r1,lsl #1
    invoke 0x268c4                 @ Z means AWB preference can be stored
    mov r0,r4
    addne r0,r0,#9
    pop {r4,lr}
    page 1
    b draw
.ltorg
select_end:
