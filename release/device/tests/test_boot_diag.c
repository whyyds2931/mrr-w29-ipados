// SPDX-License-Identifier: MIT
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../package/BootDiagUsb.c"
static char wire[200000];
static size_t wire_size,quota;
size_t qcom_usb_debug_write(const void *bytes,size_t count) {
 if(count>quota)count=quota;
 assert(wire_size+count<sizeof(wire));
 memcpy(wire+wire_size,bytes,count);wire_size+=count;quota-=count;return count;
}
int main(void) {
 struct mrr_diag_queue q={0};char text[700],out[MRR_DIAG_RECORD_BYTES];
 for(unsigned i=0;i<MRR_DIAG_RECORDS;++i) {
  snprintf(text,sizeof(text),"item %u",i);assert(mrr_diag_push(&q,text));
 }
 assert(!mrr_diag_push(&q,"overflow") && q.dropped==1);
 for(unsigned i=0;i<MRR_DIAG_RECORDS;++i) {
  assert(mrr_diag_pop(&q,out));snprintf(text,sizeof(text),"item %u\n",i);assert(!strcmp(out,text));
 }
 assert(!mrr_diag_pop(&q,out));
 q.lock=1;assert(!mrr_diag_push(&q,"interrupt") && q.dropped==2);
 assert(!mrr_diag_pop(&q,out));q.lock=0;
 memset(text,'X',sizeof(text));text[sizeof(text)-1]=0;
 assert(mrr_diag_push(&q,text));assert(mrr_diag_pop(&q,out));
 assert(strlen(out)==511 && out[510]=='\n');
 boot_diag_emit("first");boot_diag_emit("second");
 quota=2;boot_diag_flush();assert(wire_size==2 && !memcmp(wire,"fi",2));
 quota=0;boot_diag_flush();assert(wire_size==2);
 quota=100;boot_diag_flush();assert(wire_size==13 && !memcmp(wire,"first\nsecond\n",13));
 const char description[3]={'A',1,'B'};
 boot_progress_exit_description(7,description,3);boot_progress_exit_description(8,0,0);
 quota=1000;boot_diag_flush();wire[wire_size]=0;
 assert(strstr(wire,"pid=7 bytes=3 text=A?B\n"));
 assert(strstr(wire,"pid=8 bytes=0 text=<absent>\n"));
 puts("PASS: finite queue order/overflow/contention/truncation, partial USB writes, bounded reason text");
}
