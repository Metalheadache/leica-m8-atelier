@ M8 2.014 Refined Edition with AWB Hold. ARMv5TE, PXA270.
@ Only use the existing debug buffer after the three Atelier words.
@ Two aligned 32-bit words, blue in high half and red in low half.
@ Only green-unity shots qualify. No saved profile holds these gains.
.syntax unified
.arm
.text
.equ BASE,0x2703c
.equ LAST,0x153208
.equ HELD,4
.macro jump addr
    b start+(\addr-BASE)
.endm
start:
@ 0x2b67c. Caller has already copied R6 to R2 and tested kind == 2.
request:
    ldr r3,=LAST
    movne ip,#0
    strne ip,[r3]
    strne ip,[r3,#HELD]
    bxne lr
    ldr ip,[r3,#HELD]
    @ Check both 16-bit gains again before reusing the packed value.
    tst ip,#0xc000
    tstne ip,#0xc0000000
    beq start+(0x2b680-BASE)
    mov r1,ip,lsl #16
    orr r1,r1,#4
    mov r2,ip,lsr #16
    mov r2,r2,lsl #16
    orr r2,r2,#0x4000
    bx lr
restore:
    str r2,[r1,#8]
    str r2,[r1,#12]
    str r2,[r1,#16]
    jump 0x26854
.ltorg
first_end:
.org 0x29064-BASE
@ 0x3b5c8, immediately after a successful review's native neutral writes.
@ Keep r0, r2 and ip intact. Derive kind from the original job.
sample:
    ldr sb,[sl,#0x21c]
    mov sb,sb,lsl #16
    cmp sb,#0x20000
    bne done
    cmp r0,#0x4000
    blo invalid
    cmp r2,#0x4000
    bne invalid
    cmp ip,#0x4000
    blo invalid
    orr sb,r0,ip,lsl #16
    b publish
invalid:
    mov sb,#0
publish:
    ldr r3,=LAST
    str sb,[r3]
done:
    ldr sb,[fp,#-0xbc]
    jump 0x3b5cc
reset:
    str r3,[ip]
    str r3,[ip,#12]
    str r3,[ip,#16]
    jump 0x2689c
save:
    str r3,[r2]
    mov ip,#0
    str ip,[r2,#12]
    str ip,[r2,#16]
    jump 0x2690c
.ltorg
@ Two short status strings fit in the remaining space.
prompt: .asciz "Right holds last Auto WB"
locked: .asciz "WB held   Right to release"
.align 2
second_end:
.org 0x2c92c-BASE
@ Replace only the existing help string, leaving every draw call intact.
hint:
    add r2,r2,#0x20000
    ldr r3,=0x2b304
    cmp r2,r3
    bxne lr
    push {r0-r2,r4,ip,lr}
    mov lr,pc
    b state
    cmp r0,#0
    ldreq r2,[sp,#8]
    ldrne r2,=(BASE+prompt-start)
    cmp r1,#0
    ldrne r2,=(BASE+locked-start)
    str r2,[sp,#8]
    pop {r0-r2,r4,ip,pc}
@ 0x2bb48. Preserve other keys and the dialog refresh path.
key:
    cmp r1,#'r'
    bne start+(0x2bb50-BASE)
    ldr r3,[r0,#0x20]
    tst r3,#4
    bxne lr
    push {r0,r2,r4,lr}
    mov lr,pc
    b state
    orrs r3,r0,r1
    beq ordinary
    cmp r1,#0
    movne r0,#0
    str r0,[r4,#HELD]
    pop {r0,r2,r4,lr}
    jump 0x2bb78
ordinary:
    pop {r0,r2,r4,lr}
    jump 0x2bb6c
state:
    push {r3,lr}
    mov lr,pc
    ldr pc,=0x2c040
    ldr r4,=LAST
    cmp r0,#0
    mov r1,#0
    popeq {r3,pc}
    ldrh r0,[r0,#0x24]
    cmp r0,#0
    movne r0,#0
    ldreq r0,[r4]
    ldreq r1,[r4,#HELD]
    pop {r3,pc}
.ltorg
third_end:
