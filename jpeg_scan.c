// Offline verification only, for M8 baseline 4:2:2, one scan, no restarts.
// Retain every coefficient bit and only replace Huffman codewords.
#include <stdint.h>
#include <stddef.h>
#define CHECK(x) do { if (!(x)) return -__LINE__; } while(0)
int transcode(const uint8_t *src, int bytes, int mcus, const uint32_t *decode,
              const uint32_t *encode, uint32_t *counts, uint8_t *out, int capacity) {
    uint64_t input=0, output=0;
    int avail=0, bits=0, read=0, written=0;
    for (int m=0; m<mcus; m++) {
        for (int b=0; b<4; b++) {
            int pos=0;
            while(pos<64) {
                int table=(b>=2)*2+(pos!=0);
                while(avail<27) {
                    // Zero lookahead at end. Never consume a synthetic bit.
                    uint8_t v=read<bytes ? src[read] : 0;
                    input=(input<<8)|v; avail+=8; read++;
                }
                uint32_t entry=decode[table*65536+((input>>(avail-16))&65535)];
                int len=entry>>8, sym=entry&255, extra=sym&15;
                CHECK(len>=1 && len<=16 && extra<=11);
                avail-=len+extra;
                CHECK(avail>=0 && read*8-avail<=bytes*8);
                counts[table*256+sym]++;
                uint32_t dest=encode[table*256+sym];
                CHECK((dest>>16)>0 && (dest>>16)<=16);
                output=(output<<(dest>>16))|(dest&65535);
                output=(output<<extra)|((input>>avail)&((1u<<extra)-1));
                bits+=(dest>>16)+extra;
                while(bits>=8) {
                    bits-=8;
                    CHECK(written+2<=capacity);
                    uint8_t v=output>>bits;
                    out[written++]=v;
                    if(v==255) out[written++]=0;
                }
                if(!pos) { CHECK(sym<=11); pos++; }
                else if(!sym) break;
                else { CHECK(extra<=10 && (extra || sym==240)); pos+=1+(sym>>4); }
                CHECK(pos<=64);
            }
        }
    }
    CHECK(bytes*8-(read*8-avail)<8);
    if(bits>0) { CHECK(written<capacity); out[written++]=output<<(8-bits); }
    return written;
}
