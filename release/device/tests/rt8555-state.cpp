#include "../package/MrrRt8555State.h"
#include "../package/MrrRt8555Pins.h"
#include "../package/BootProgressCore.h"
#include <cassert>
#include <cstdio>
using State = MrrRt8555State;
using Tx = State::Transfer;

static void initialize(State &s, unsigned level) {
    Tx tx;
    for (unsigned i=0;i<11;++i) {
        assert(s.next(0,false,0,tx));
        assert(tx.length==2 && tx.readLength==0 && tx.bytes[0]!=4 && tx.bytes[0]!=5);
        assert(!s.next(0,false,0,tx)); // only one transfer in flight
        assert(s.complete(true,0,0));
    }
    assert(s.next(0,false,0,tx) && tx.readLength==2 && tx.bytes[0]==4);
    assert(s.complete(true,level | 0xa000,0));
    assert(s.started && s.written==(int)level);
    assert(!s.next(0,false,0,tx)); // other half has not initialized: never write zero
}
static void write(State &s, unsigned target, unsigned ms) {
    Tx tx;
    assert(s.next(target,true,ms,tx) && tx.bytes[0]==8 && tx.bytes[1]==0x70);
    assert(s.complete(true,0,ms));
    assert(s.next(target,true,ms,tx) && tx.length==3 && !tx.readLength);
    assert(tx.bytes[0]==4 && tx.bytes[1]==(target&255));
    assert(tx.bytes[2]==(0xa0|(target>>8)));
    assert(s.complete(true,0,ms));
    assert(s.written!=(int)target); // ACK of write alone is not verification
    assert(s.next(target,true,ms,tx) && tx.readLength==2);
}
int main() {
    // GPIO154 can be EGPIO capable: selecting GPIO must claim, not release, ownership.
    assert(MrrRt8555Pins::gpioOutput(0x800)==0x1a00);
    assert(MrrRt8555Pins::gpioOutput(0)==0x200);
    assert(MrrRt8555Pins::gpioOutput(0x1000)==0x1200); // preserve reserved bit on a non-capable pin
    assert(MrrRt8555Pins::gpioOutput(0x9ff)==0x1bc0); // preserve output drive strength
    assert(MrrRt8555Pins::i2c(0x800)==0x1804);
    assert(MrrRt8555Pins::i2c(0x1fff)==0x1c04); // keep unrelated bit10 while selecting 2mA/no pull/QUP
    assert(!MrrRt8555Pins::owned(0x800));
    assert(MrrRt8555Pins::owned(0x1800) && MrrRt8555Pins::owned(0));
    Tx tx;
    for (unsigned first=0;first<2;++first) {
        State s[2];initialize(s[first],210);initialize(s[1-first],74);
        assert(!s[first].next(210,true,0,tx));
        write(s[1-first],210,0);
        assert(s[1-first].complete(true,0xa0d2,0));
        assert(s[0].written==210 && s[1].written==210);
    }
    State init;
    assert(init.next(0,false,0,tx));assert(!init.complete(false,0,0));
    assert(!init.started && init.initIndex==0 && init.needsWork(0,false));
    assert(!init.next(0,false,99,tx));
    assert(init.next(0,false,100,tx) && tx.bytes[0]==0 && tx.bytes[1]==0xc3);
    assert(init.complete(true,0,100) && init.initIndex==1);

    State s;initialize(s,210);
    write(s,74,0);assert(!s.complete(true,0xa049,0)); // wrong value read back
    assert(s.written==-1 && s.needsWork(74,true));
    assert(!s.next(74,true,99,tx));
    write(s,74,100);assert(!s.complete(false,0,100)); // read timeout
    assert(s.written==-1 && s.retryAt==300);
    write(s,74,300);assert(s.complete(true,0xa04a,300));
    assert(s.written==74 && s.failures==0 && !s.next(74,true,300,tx));

    assert(s.next(37,true,300,tx));assert(s.complete(true,0,300));
    assert(s.next(37,true,300,tx));assert(!s.complete(false,0,300)); // failed write
    assert(s.written==-1);
    write(s,0,400);assert(s.complete(true,0xa000,400)); // newest target replaces failed old request
    assert(s.written==0);
    write(s,37,400); // newer target during transaction waits for current verification
    assert(s.complete(true,0xa025,400));
    write(s,74,400);assert(s.complete(true,0xa04a,400));

    State stuck;
    for(unsigned i=0;i<30;++i) {
        auto t=stuck.retryAt;assert(stuck.next(0,false,t,tx));
        assert(!stuck.complete(false,0,t));assert(stuck.retryAt-t<=1000);
        assert(!stuck.next(0,false,stuck.retryAt-1,tx));
    }
    assert(State::panelLevel(0)==0 && State::panelLevel(1)==8);
    assert(State::panelLevel(16)==15 && State::panelLevel(255)==254);
    assert(State::panelLevel(256)==255); // exactly matches the single vendor adjustment
    assert(State::panelLevel(1023)==910);
    // The enabled mode 2 must report a stall/deadline without parking the OS.
    bp_core progress{};progress.continuous=1;progress.limit=120;progress.stall=30;
    bp_stage(&progress,"userland",0);bp_char(&progress,'x');
    assert(bp_poll(&progress,30,0,0,0)==1 && !progress.frozen);
    assert(bp_poll(&progress,120,0,0,0)==2 && !progress.frozen);
    assert(bp_poll(&progress,300,0,0,0)==2 && !progress.frozen);
    puts("PASS: both startup orders, contiguous writes, readback mismatch, init/write/read failures, backoff and target changes");
    puts("PASS: continuous boot diagnostics do not freeze at stall/deadline");
    puts("PASS: TLMM GPIO ownership, I2C mux/drive/pull and unrelated-bit preservation");
}
