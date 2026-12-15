@ Assembled after film_page.s. No writes to user profiles. The selection
@ uses the same volatile buffer as the upstream profile picker, unused
@ in the Tungsten base. The currently highlighted row lives in the dialog.
    .org 0x2bae4 - BASE
awb_stub:
    mov     r0, #0
    bx      lr
    .equ MODE, 0x1531fc
    .equ MARK, 0x57420000
    .equ PICK, 0x41574200

open_wb:
    ldr     r3, =MODE
    ldr     r2, [r3]
    ldr     r3, =MARK
    sub     r2, r2, r3
    cmp     r2, #2
    movhi   r2, #0
    la      r3, vt_wb
    str     r3, [r0]
    b       wb_move
wb_key:
    and     r1, r1, #255
    cmp     r1, #'m'
    beq     close
    cmp     r1, #'i'
    beq     show_stats
    ldr     r2, [r0, #CURSOR]
    ldr     r3, =PICK
    sub     r2, r2, r3
    cmp     r2, #2
    bhi     close
    cmp     r1, #'s'
    beq     wb_save
    cmp     r1, #'w'
    cmpne   r1, #'d'
    cmpne   r1, #'r'
    beq     wb_next
    cmp     r1, #'c'
    cmpne   r1, #'u'
    cmpne   r1, #'l'
    bxne    lr
    subs    r2, r2, #1
    movmi   r2, #2
    b       wb_move
wb_next:
    add     r2, r2, #1
    cmp     r2, #3
    moveq   r2, #0
wb_move:
    ldr     r3, =PICK
    orr     r2, r2, r3
    str     r2, [r0, #CURSOR]
    ldr     r3, [r0]
    ldr     pc, [r3, #0x1c]
wb_save:
    ldr     r3, [r0, #0x20]
    tst     r3, #4
    bne     close
    ldr     r3, =MARK
    orrs    r3, r3, r2
    cmp     r2, #0
    moveq   r3, #0
    ldr     r2, =MODE
    str     r3, [r2]
    b       close
vt_wb:
    .word   0xCD34C, 0xCD354, 0xCD35C, 0xCD364, 0x9A8D0, 0xD1E6C, 0xD1EB4, 0x9A47C
    .word   0xCD36C, 0x605AC, 0x9A8F0, BASE + (wb_key - stub), 0x9ACD8, 0x9AD68, 0x9AD6C, 0x40360
    .word   0xCD370, 0xCD374, BASE + (wb_title - stub), BASE + (wb_paint - stub), 0, 0
wb_title:
    push    {r4, lr}
    mov     r0, #0
    mov     r1, #0
    mov     r2, #320
    mov     r3, #31
    ldr     ip, =BAR
    lcall   fill
    mov     r0, #11
    mov     r1, #6
    la      r2, wb_heading
    ldr     r3, =(WHITE | F3)
    lcall   text
    mov     r0, #308
    mov     r1, #6
    la      r2, wb_scope
    ldr     r3, =(GREY | F3)
    lcall   text_r
    mov     r0, #11
    mov     r1, #215
    la      r2, wb_hint
    ldr     r3, =(GREY | F3)
    lcall   text
    pop     {r4, pc}
wb_paint:
    push    {r4-r8, lr}
    ldr     r6, [r0, #CURSOR]
    ldr     r2, =PICK
    sub     r6, r6, r2
    ldr     r3, =MODE
    ldr     r7, [r3]
    ldr     r3, =MARK
    sub     r7, r7, r3
    cmp     r7, #2
    movhi   r7, #0
    mov     r4, #0
    mov     r5, #39
    adr     r8, wb_names
wb_row:
    cmp     r4, r6
    bne     wb_plain
    mov     r0, #7
    mov     r1, r5
    mov     r2, #304
    mov     r3, #45
    ldr     ip, =BAR
    lcall   fill
    mov     r0, #7
    mov     r1, r5
    mov     r2, #4
    mov     r3, #45
    ldr     ip, =RED
    lcall   fill
wb_plain:
    mov     r0, #21
    add     r1, r5, #10
    ldr     r2, [r8], #4
    ldr     r3, =(WHITE | F4)
    lcall   text
    cmp     r4, r7
    bne     wb_more
    mov     r0, #300
    add     r1, r5, #12
    la      r2, active
    ldr     r3, =(WHITE | F3)
    lcall   text_r
wb_more:
    add     r4, r4, #1
    add     r5, r5, #48
    cmp     r4, #3
    blo     wb_row
    mov     r0, #12
    mov     r1, #186
    la      r2, wb_auto
    ldr     r3, =(GREY | F3)
    lcall   text
    pop     {r4-r8, pc}
wb_names:
    .word BASE+(original-stub), BASE+(natural-stub), BASE+(ambient-stub)
original:   .asciz "Leica Original"
natural:    .asciz "Atelier Natural"
ambient:    .asciz "Atelier Ambient"
wb_heading: .asciz "Auto WB"
wb_scope:   .asciz "Until restart"
wb_hint:    .asciz "SET Apply    MENU Exit    INFO Stats"
wb_auto:    .asciz "Applies only with WB set to Auto"
    .align 2
    .ltorg
