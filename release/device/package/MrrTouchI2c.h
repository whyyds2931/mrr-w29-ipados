// SPDX-License-Identifier: BSD-2-Clause-Patent
#pragma once
#include "GeniI2c.h"
#include "MrrTouchClock.h"
// Separate from the qualified dual-backlight transport. Register definitions:
// Linux include/linux/soc/qcom/geni-se.h and drivers/i2c/busses/i2c-qcom-geni.c.
// FIFO reads are drained before CMD_DONE; a ten-finger packet exceeds one FIFO.
class MrrTouchI2c {
    GeniIo io = {};
    unsigned phase = 0, tx = 0, txLength = 0, length = 0, received = 0;
    enum {Idle, Tx, WriteDone, Rx, Cancel, Abort};
    static constexpr unsigned rxWatermark = 1u << 26, rxLast = 1u << 27;
    static constexpr unsigned fifoErrors = (1u << 24) | (1u << 25) | (1u << 28) | (1u << 29);
    unsigned seen=0;
    unsigned rd(unsigned r) {return io.read(io.ctx,r);}
    void wr(unsigned r,unsigned v) {io.write(io.ctx,r,v);}
    void cancel(unsigned why,unsigned status) {
        error=why; errorStatus=status;
        trace[0]=phase;trace[1]=seen;trace[2]=status;trace[3]=rd(0x40);trace[4]=rd(0x908);
        trace[5]=rd(0x800);trace[6]=rd(GENI_RX_FIFO_STATUS);trace[7]=rd(GENI_M_CMD0);
        trace[8]=rd(GENI_CLK_CFG);trace[9]=rd(0x814);trace[10]=why;trace[11]=rd(GENI_M_IRQ_EN);
        wr(GENI_TX_WATERMARK,0); wr(GENI_M_CMD_CTRL,GENI_CMD_CTRL_CANCEL); phase=Cancel;
    }
    int finish(bool good) {phase=Idle; wr(GENI_TX_WATERMARK,0); return good?GeniDone:GeniFailed;}
public:
    unsigned char data[83] = {};
    unsigned error = 0, errorStatus = 0;
    // Exact handoff evidence: IF_DISABLE, SCL, active, RX words, DMA, GSI,
    // FIFO enable control and final refusal code. Retained even after recovery.
    unsigned setup[8] = {};
    unsigned clock[20] = {};
    unsigned trace[12] = {};
    bool wedged = false;
    bool busy() const {return phase!=Idle;}
    bool prepare(const GeniIo &ops,unsigned &config,const GeniIo *gcc=nullptr,void (*delay)(unsigned)=nullptr) {
        io=ops;
        error=0;
        config=((rd(GENI_FW_REVISION)>>8)&255)<<24 | (rd(GENI_CLK_CFG)&0xffffff);
        const unsigned regs[]={GENI_IF_DISABLE,GENI_SCL_COUNTERS,0x40,GENI_RX_FIFO_STATUS,GENI_DMA_MODE,0xe18,0x2008};
        for(unsigned i=0;i<7;++i)setup[i]=rd(regs[i]);
        setup[7]=0;
        if((config>>24)!=3){error=0x101;setup[7]=error;return false;}
        if(setup[2]&1){error=GeniErrBusy;setup[7]=error;return false;}
        if(gcc) {
            error=MrrTouchClock::configure(*gcc,io,delay,clock);
            config=((rd(GENI_FW_REVISION)>>8)&255)<<24 | (rd(GENI_CLK_CFG)&0xffffff);
            if(error){setup[7]=error;return false;}
        }
        if(!(config&1)||!rd(GENI_SCL_COUNTERS)){error=0x102;setup[7]=error;return false;}
        // Linux qcom-geni-se.c geni_configure_xfer_mode(FIFO) and the FIFO
        // interface control used by its firmware loader. Same I2C firmware;
        // no program-RAM write, no wrapper reset, no global DMA/SMMU change.
        wr(0xe18,0); // no GPI events from this SE after ownership transfer
        wr(GENI_SE_IRQ_EN,0); // timer polling owns this engine
        wr(GENI_DMA_MODE,rd(GENI_DMA_MODE)&~1u);
        wr(0x2008,rd(0x2008)&~1u);
        if(rd(GENI_IF_DISABLE)&1){error=0x103;setup[7]=error;return false;}
        // An idle boot-loader transaction can leave unread response words.
        // Drain only the reported bounded FIFO, never pretend they are a frame.
        unsigned words=rd(GENI_RX_FIFO_STATUS)&0x1ffffff;
        if(words>32){error=0x104;setup[7]=error;return false;}
        for(unsigned i=0;i<words;++i)(void)rd(GENI_RX_FIFO);
        if(rd(GENI_RX_FIFO_STATUS)&0x1ffffff){error=0x105;setup[7]=error;return false;}
        // Linux geni_se_io_init: idle output defaults + local clock gating.
        wr(0x28,rd(0x28)|0x7f);wr(0x24,0x7f);wr(0x20,1);
        wr(0xe30,rd(0xe30)|15); // qcom-geni-se.c: local AHB/DMA clock gating
        wr(GENI_TX_PACK0,0x7f8fe); wr(GENI_TX_PACK1,0xffefe);
        wr(GENI_RX_PACK0,0x7f8fe); wr(GENI_RX_PACK1,0xffefe); wr(GENI_BYTE_GRAN,0);
        wr(GENI_TX_WATERMARK,0); wr(0x810,1); // RX watermark, one FIFO word
        // Linux geni_se_init also programs the ready-for-receive watermark.
        // Zero can backpressure the receiver even with an empty RX FIFO.
        // SM8250 SE_HW_PARAM_0[e24] reports TX depth in bits21:16; Linux I2C
        // uses that depth for RFR. Bound to this implementation's FIFO limit.
        unsigned depth=(rd(0xe24)>>16)&63;
        if(depth<2||depth>32){error=0x107;setup[7]=error;return false;}
        wr(0x814,depth);
        if(rd(0x814)!=depth){error=0x108;setup[7]=error;return false;}
        wr(GENI_M_IRQ_CLEAR,0xffffffff);
        wr(GENI_M_IRQ_EN,GENI_M_IRQ_WANTED|rxWatermark|rxLast|fifoErrors);
        // Timer owns the engine. Disable its external M interrupt route to avoid
        // an unclaimed level IRQ, preserving the other routes and shared wrapper.
        wr(GENI_SE_IRQ_EN,rd(GENI_SE_IRQ_EN)&~GENI_SE_M_IRQ_EN);
        return true;
    }
    // A boot-loader command must acknowledge cancellation before FIFO handoff.
    void recover(){cancel(GeniErrBusy,rd(GENI_M_IRQ_STATUS));}
    bool start(unsigned reg,unsigned bytes,bool ack=false) {
        if(busy() || wedged || (!ack && (!bytes || bytes>sizeof(data))))return false;
        tx=(reg>>8)|((reg&255)<<8); txLength=ack?3:2; length=ack?0:bytes;
        received=0; error=errorStatus=0;seen=0;
        for(unsigned i=0;i<sizeof(data);++i)data[i]=0;
        wr(GENI_TX_LEN,txLength);
        wr(GENI_M_CMD0,(GENI_OP_WRITE<<27)|(0x5du<<9)|(ack?0:GENI_STOP_STRETCH));
        wr(GENI_TX_WATERMARK,1); phase=Tx; return true;
    }
    int poll() {
        if(!busy())return GeniPending;
        unsigned status=rd(GENI_M_IRQ_STATUS);
        seen|=status;
        if(!status)return GeniPending;
        // Clear the observed command status before starting the repeated read.
        // FIFO watermark is level-triggered and is serviced in this same call.
        wr(GENI_M_IRQ_CLEAR,status);
        if(phase==Cancel || phase==Abort) {
            if(status & (phase==Cancel?GENI_M_CMD_CANCEL:GENI_M_CMD_ABORT)) {
                // Bound stale FIFO cleanup; no new transfer until it is empty.
                unsigned words=rd(GENI_RX_FIFO_STATUS)&0x1ffffff;
                if(words>32){wedged=true;return finish(false);}
                for(unsigned i=0;i<words;++i)(void)rd(GENI_RX_FIFO);
                if(rd(GENI_RX_FIFO_STATUS)&0x1ffffff)wedged=true;
                return finish(false);
            }
            return GeniPending;
        }
        if(status&(GENI_M_ERRORS|fifoErrors)){cancel(GeniErrBus,status);return GeniPending;}
        if(phase==Tx && (status&GENI_M_TX_WATERMARK)) {
            wr(GENI_TX_FIFO,tx);wr(GENI_TX_WATERMARK,0);phase=WriteDone;
        }
        if(phase==Rx && (status&(rxWatermark|rxLast|GENI_M_CMD_DONE))) {
            const unsigned words=rd(GENI_RX_FIFO_STATUS)&0x1ffffff;
            if(words>32 || words>(length-received+3)/4) {
                cancel(GeniErrState,status);return GeniPending;
            }
            for(unsigned i=0;i<words;++i) {
                unsigned word=rd(GENI_RX_FIFO);
                for(unsigned j=0;j<4 && received<length;++j,word>>=8)data[received++]=(unsigned char)word;
            }
        }
        if(!(status&GENI_M_CMD_DONE))return GeniPending;
        if(phase==WriteDone) {
            if(!length)return finish(true);
            wr(GENI_RX_LEN,length);wr(GENI_M_CMD0,(GENI_OP_READ<<27)|(0x5du<<9));phase=Rx;
            return GeniPending;
        }
        if(phase==Rx && received==length)return finish(true);
        cancel(GeniErrNoData,status);return GeniPending;
    }
    int timeout() {
        if(phase==Idle)return GeniPending;
        if(phase==Cancel){wr(GENI_M_CMD_CTRL,GENI_CMD_CTRL_ABORT);phase=Abort;return GeniPending;}
        if(phase==Abort){wedged=true;return finish(false);}
        cancel(GeniErrTimeout,rd(GENI_M_IRQ_STATUS));return GeniPending;
    }
    void disable() {wr(GENI_TX_WATERMARK,0);wr(GENI_M_IRQ_EN,0);}
};
