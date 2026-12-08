// SPDX-License-Identifier: MIT
#include <stdint.h>
#include <string.h>
#include <kern/misc_protos.h>
#include "BootDiagUsb.h"
#include "BootDiagQueue.h"
#include "QcomXnuUsbDebug/include/QcomXnuUsbDebug.h"
static struct mrr_diag_queue queue;
void boot_diag_emit(const char *text) { if(text)mrr_diag_push(&queue,text); }
void boot_progress_exit_description(int pid,const char *text,unsigned bytes) {
 char out[MRR_DIAG_RECORD_BYTES];
 unsigned n=(unsigned)snprintf(out,sizeof(out),"MRR REASON pid=%d bytes=%u text=",pid,bytes);
 if(!text || !bytes){snprintf(out+n,sizeof(out)-n,"<absent>");boot_diag_emit(out);return;}
 for(unsigned i=0;i<bytes && text[i] && n<sizeof(out)-1;++i) {
  unsigned char c=(unsigned char)text[i];out[n++]=c>=32 && c<127?(char)c:'?';
 }
 out[n]=0;boot_diag_emit(out);
}
void boot_diag_flush(void) {
 // Sole consumer: normal boot monitor, outside display/process/USB guards.
 // Preserve partially accepted records across ticks; never spin on backpressure.
 static char pending[MRR_DIAG_RECORD_BYTES];
 static size_t offset,length;
 static unsigned long long reported_drop;
 unsigned long long dropped=__atomic_load_n(&queue.dropped,__ATOMIC_RELAXED);
 if(dropped!=reported_drop) {
  char note[96];snprintf(note,sizeof(note),"MRR DIAG lost_records=%llu",dropped);
  if(mrr_diag_push(&queue,note))reported_drop=dropped;
 }
 for(unsigned budget=0;budget<32;++budget) {
  if(offset==length) {
   if(!mrr_diag_pop(&queue,pending))break;
   length=strlen(pending);offset=0;
  }
  size_t sent=qcom_usb_debug_write(pending+offset,length-offset);
  offset+=sent;
  if(offset<length)break;
 }
}
