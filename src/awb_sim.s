// Harness for the BF561 simulator only. The unmodified gain routine or
// its patched equivalent is loaded at 0x220b0 with the same relative
// placement of the signed division helper and the same calling convention.
.text
    P0.L = 0;
    P0.H = 0x200;
    SP = P0;
    SP += -16;
    P3.L = 0;
    P3.H = 3;
    P4 = [P3];
    P3 += 16;
    P5 = 7;
    R4 = 4;
    R5 = 5;
    R6 = 6;
    R7 = 7;
next:
    R0 = P3;
    P0 = 0x200 (Z);
    P0 = P3 + P0;
    R1 = P0;
    P0 += 0x20;
    R2 = P0;
    P0.L = 0x20b0;
    P0.H = 2;
    CALL (P0);
    R0 = W[P3+0x222] (Z);
    R1 = W[P3+0x224] (Z);
    R2 = W[P3+0x226] (Z);
    R3 = [P3+0x1e4];
    DBG R0;
    DBG R1;
    DBG R2;
    DBG R3;
    R3 = [P3+0x1e8];
    DBG R3;
    DBG R4;
    DBG R5;
    DBG R6;
    DBG R7;
    DBG P5;
    DBG SP;
    P0 = 0x240 (Z);
    P3 = P3 + P0;
    P4 += -1;
    CC = P4 == 0;
    IF !CC JUMP next;
    HLT;
