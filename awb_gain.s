// M8 BF561 core A. Offsets in this assembly are relative to the camera's
// existing signed division routine. Only the interpolation window is used.
// The prologue saves R4-R7 and P3-P5. P4 = AWB scratch, P3 = shot data,
// P5 = fixed, word-aligned calibration base. All coefficients are per body.
.text
divide:
.org 0x20be-0x1e0c
gain_start:
    R0 = W[P4+0x14] (X);
    R1 = W[P4+0x18] (X);
    R5 = R0 + R1;
    R0 = W[P4+0x0c] (X);
    R1 = W[P4+0x10] (X);
    R6 = R0 + R1;
    R0 = W[P4+0x12] (X);
    R1 = R5;
    R0 <<= 13;
    CALL divide;
    R4 = R0;
    R0 = W[P4+0x0a] (X);
    R1 = R6;
    R0 <<= 13;
    CALL divide;
    R7 = R0;
    R0 = R4 - R0;
    R0 <<= 2;
    R1 = [P5+4];
    R2 = [P5+8];
    R1 = R1 - R2;
    CALL divide;
    R4 = MIN(R4,R7);
    R7 <<= 2;
    R1 = [P5+8];
    R2 = [P4+0x1dc];
    R3 = [P4+0x1cc];
    CALL adjust;
    R7 = R0;
    [P4+0x1e4] = R0;
    R0 = W[P4+0x16] (X);
    R1 = R5;
    R0 <<= 13;
    CALL divide;
    R4 = R0;
    R0 = W[P4+0x0e] (X);
    R1 = R6;
    R0 <<= 13;
    CALL divide;
    R5 = R7;
    R7 = R0;
    R0 = R4 - R0;
    R0 <<= 2;
    R1 = [P5+12];
    R2 = [P5+16];
    R1 = R1 - R2;
    CALL divide;
    R4 = MAX(R4,R7);
    R7 <<= 2;
    R1 = [P5+16];
    R2 = [P4+0x1e0];
    R3 = [P4+0x1d0];
    CALL adjust;
    R7 = R5;
    R1 = R0;
    [P4+0x1e8] = R1;
    JUMP.S finish;

// R0 = stock slope, R1 = reference axis, R2 = stock constrained estimate,
// R3 = weighted estimate, R4 = cooler endpoint, R7 = intercept in Q14.
adjust:
    R1 = R2 - R1;
    R1 *= R0;
    R7 = R7 + R1;
    // Use the Auto WB request only. The estimator overwrites these two
    // temporary fields with red and green before the camera uses them.
    R1 = W[P3] (Z);
    CC = R1 == 2;
    IF !CC JUMP unchanged;
    R1 = [P3+4];
    P0 = R0;
    R0.L = 0x5441;
    R0.H = 0x384d;
    CC = R1 == R0;
    IF !CC JUMP unchanged;
    R0 = P0;
    R1 = W[P3+2] (Z);
    P0 = R0;
    R0 = 0x412 (Z);
    CC = R1 == R0;
    IF CC JUMP ambient;
    R0 += -1;
    CC = R1 == R0;
    R0 = P0;
    IF !CC JUMP unchanged;
    // Natural backs off where the classified estimate has little support.
    R1 = W[P4+0x170] (X);
    R4 = 36;
    CC = R1 < R4;
    IF CC JUMP unchanged;
    R1 = [P4+0x1c8];
    CC = R1 <= 0;
    IF CC JUMP unchanged;
    R3 = R3 - R2;
    R3 *= R0;
    R3 += 2;
    R3 >>>= 2;
    JUMP.S bound;
ambient:
    R4 <<= 2;
    R3 = R4 - R7;
    R3 += 4;
    R3 >>>= 3;
bound:
    R1 = 0x1100 (Z);
    CC = R7 < R1;
    IF CC JUMP unchanged;
    R1 = 0x3e00 (Z);
    CC = R1 < R7;
    IF CC JUMP unchanged;
    R1 = R7 >> 5;
    R2 = -R1;
    R3 = MIN(R3,R1);
    R3 = MAX(R3,R2);
    R7 = R7 + R3;
unchanged:
    R0 = R7;
    RTS;
.org 0x21e0-0x1e0c
finish:
    R3 = 0x4000 (Z);
    CC = R7 <= R3;
gain_end:
