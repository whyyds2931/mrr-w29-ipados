// SPDX-License-Identifier: MIT
// Finite CPU-only diagnostic records. Producers never wait or service USB.
#ifndef MRR_BOOT_DIAG_QUEUE_H
#define MRR_BOOT_DIAG_QUEUE_H
#include <stddef.h>
#define MRR_DIAG_RECORD_BYTES 512u
#define MRR_DIAG_RECORDS 128u
struct mrr_diag_queue {
 unsigned lock,head,tail,count;
 unsigned long long dropped;
 char records[MRR_DIAG_RECORDS][MRR_DIAG_RECORD_BYTES];
};
static int mrr_diag_push(struct mrr_diag_queue *q,const char *text) {
 if(__atomic_exchange_n(&q->lock,1,__ATOMIC_ACQUIRE)) {
  __atomic_fetch_add(&q->dropped,1,__ATOMIC_RELAXED);return 0;
 }
 if(q->count==MRR_DIAG_RECORDS) {
  __atomic_fetch_add(&q->dropped,1,__ATOMIC_RELAXED);
  __atomic_store_n(&q->lock,0,__ATOMIC_RELEASE);return 0;
 }
 char *out=q->records[q->head];unsigned i=0;
 for(;i<MRR_DIAG_RECORD_BYTES-2 && text[i];++i)out[i]=text[i];
 out[i++]='\n';out[i]=0;
 q->head=(q->head+1)%MRR_DIAG_RECORDS;++q->count;
 __atomic_store_n(&q->lock,0,__ATOMIC_RELEASE);return 1;
}
static int mrr_diag_pop(struct mrr_diag_queue *q,char out[MRR_DIAG_RECORD_BYTES]) {
 if(__atomic_exchange_n(&q->lock,1,__ATOMIC_ACQUIRE))return 0;
 int found=q->count!=0;
 if(found) {
  unsigned i=0;do {out[i]=q->records[q->tail][i];}while(out[i++] && i<MRR_DIAG_RECORD_BYTES);
  q->tail=(q->tail+1)%MRR_DIAG_RECORDS;--q->count;
 }
 __atomic_store_n(&q->lock,0,__ATOMIC_RELEASE);return found;
}
#endif
