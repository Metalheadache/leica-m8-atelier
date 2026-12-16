@ Runs in the regular review request, immediately before the 78-byte
@ develop block is passed to Leica's sender. The slot's 3 gain halfwords
@ are outputs for Auto WB only. Manual, Kelvin, presets and grey-card
@ measurement have no mode tag. Do not change the stored camera settings.
    .org 0x2b670-BASE
awb_request:
    mov     r2, r6                  @ original MOV at 3b54c
    mov     ip, r1, lsl #16
    cmp     ip, #0x20000
    bxne    lr
    ldr     r3, =0x1531fc
    ldr     ip, [r3]
    ldr     r3, =0x57420000
    sub     ip, ip, r3
    cmp     ip, #1
    cmpne   ip, #2
    bxne    lr
    ldr     r1, =0x04100002
    orr     r1, r1, ip, lsl #16
    ldr     r2, =0x384d5441
    bx      lr
    .ltorg
awb_request_end:
