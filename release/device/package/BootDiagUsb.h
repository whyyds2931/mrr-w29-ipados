// SPDX-License-Identifier: MIT
#ifndef MRR_BOOT_DIAG_USB_H
#define MRR_BOOT_DIAG_USB_H
void boot_diag_emit(const char *text);
void boot_diag_flush(void);
void boot_progress_exit_description(int pid,const char *text,unsigned bytes);
#endif
