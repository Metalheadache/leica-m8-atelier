// Simulator only. Run Leica's unpack and both table pointer selectors.
// The Python harness places the firmware excerpts and return instructions.
.text
    P0.L = 0;
    P0.H = 0x200;
    SP = P0;
    P5.L = 0;
    P5.H = 4;
    P3.L = 0;
    P3.H = 5;
    P4.L = 0x7dc;
    P4.H = 0xff80;
    R0.L = 0;
    R0.H = 6;
    [P4] = R0;
    P0 = R0;
    R0 = [P0+4];
    [P4+4] = R0;
    R0 = [P0+8];
    [P4+8] = R0;
    R0 = [P0+0x14];
    [P4+0x38] = R0;
    R6 = [P5];
    P5 += 4;
next:
    R7 = [P5];
    P0.L = 0x6982;
    P0.H = 3;
    CALL (P0);
    [--SP] = P5;
    P5 = P3;
    P3.L = 0;
    P3.H = 7;
    P0.L = 0x5310;
    P0.H = 3;
    CALL (P0);
    P3 = P5;
    P5 = [SP++];
    R0 = [P4+0x1c];
    R1 = [P4+0x24];
    DBG R0;
    DBG R1;
    P5 += 0x30; P5 += 0x24;
    R6 += -1;
    CC = R6 == 0;
    IF !CC JUMP next;
    HLT;
.org 0x200
    RTS;
.org 0x204
    [--SP] = RETS;
.org 0x208
    RETS = [SP++];
    RTS;
