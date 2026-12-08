// SPDX-License-Identifier: BSD-2-Clause-Patent
// No-op definitions of the probe hooks the patched XNU references while alioth_defconfig leaves their component out.
// Each hook runs only on its boot argument, which board.toml does not pass; the kernel link needs the symbol anyway.

// offline-component-load-probes.patch, bsd_init: called on offline-legacy-register=1.
// CONFIG_XNU_NATIVE_LEGACY_DISPLAY is now on, so libNativeLegacyDisplay.late.a defines this
// entry and the kernel calls the real one. The stub is gone: keeping it was a duplicate symbol
// at the link. Set the displayed switch back to n and this definition has to come back with it.
#include <stdint.h>
#include <stdbool.h>

#if !XNU_NATIVE_LEGACY_DISPLAY
// Weak here, unlike the alioth original: on this Linux build scripts/inject-linux-link-stubs.py
// (build-xnu-4k-baseline.sh:82) already defines this hook inside bsd_init.o, and a second strong
// definition is a hard `duplicate symbol` at the link. alioth escapes that because it enables
// CONFIG_XNU_NATIVE_LEGACY_DISPLAY, which takes the #if !XNU_NATIVE_LEGACY_DISPLAY branch out.
// Weak keeps the same decline-yourself behaviour while letting the kernel-side stub win.
__attribute__((weak)) void native_legacy_display_probe(void);
__attribute__((weak)) void native_legacy_display_probe(void)
{
}

#endif

// ShengUfs imports this as a weak reference, which a kernel link still has to resolve.
// alioth leaves CONFIG_XNU_BOOT_PROGRESS unset, so libBootProgress.a is not linked.
// Weak here, so enabling that option later keeps the real definition.
__attribute__((weak)) void boot_progress_poll(void);
__attribute__((weak)) void boot_progress_poll(void)
{
}

// Legacy display imports these as optional hand-off hooks.  With BootProgress
// unselected there is no competing framebuffer writer: grant scanout
// immediately, retain no diagnostic anchor, and make status updates no-ops.
__attribute__((weak)) int boot_progress_prepare_scanout(void)
{
	return 1;
}
__attribute__((weak)) void boot_progress_cancel_scanout(void)
{
}
__attribute__((weak)) void boot_progress_stage(const char *stage)
{
	(void)stage;
}
__attribute__((weak)) int boot_progress_pulse_anchor(uintptr_t address, uint64_t bytes,
    unsigned width, unsigned height, unsigned stride)
{
	(void)address;
	(void)bytes;
	(void)width;
	(void)height;
	(void)stride;
	return 0;
}

// The MRR-W29 userspace-display build does not select the Adreno kernel
// driver.  Resolve the optional diagnostics conservatively: no trace ring and
// no known fence state.  Real providers override every weak definition.
__attribute__((weak)) int native_gpu_trace_enabled(void)
{
	return 0;
}
__attribute__((weak)) void native_gpu_trace_record(uint32_t event, uint32_t pid,
    const uint64_t *values, uint32_t count)
{
	(void)event;
	(void)pid;
	(void)values;
	(void)count;
}
__attribute__((weak)) bool native_adreno_fences(uint32_t *submitted, uint32_t *retired)
{
	if (submitted) *submitted = 0;
	if (retired) *retired = 0;
	return false;
}
__attribute__((weak)) bool native_adreno_fences_detail(uint32_t *submitted,
    uint32_t *retired, uint32_t *detail)
{
	if (submitted) *submitted = 0;
	if (retired) *retired = 0;
	if (detail) *detail = 0;
	return false;
}

/* Adreno650 optional diagnostics and platform hooks.  The A650 fork imports
 * these weakly and guards every use, but ld64 still requires definitions in a
 * static kernel.  MRR has no T970 touch RPMh lock or persistent BootLog export;
 * declining those paths is the board-accurate result. */
__attribute__((weak)) volatile uint32_t native_gpu_dcvs[15];
__attribute__((weak)) unsigned int native_pmap_user_mappings(unsigned int page,
    void **pmap, uint64_t *va, char *name)
{
	(void)page;
	(void)pmap;
	(void)va;
	(void)name;
	return 0;
}
__attribute__((weak)) int boot_log_export_put(uint32_t generation, uint32_t total,
    uint32_t offset, const void *data, uint32_t size)
{
	(void)generation;
	(void)total;
	(void)offset;
	(void)data;
	(void)size;
	return -1;
}
__attribute__((weak)) void t970_rpmh_lock(void) {}
__attribute__((weak)) void t970_rpmh_unlock(void) {}

/* The A650 CPU helper can adopt pages from XNU's optional outside-memory
 * window.  iPadOS 17 on this board does not select that patch.  A null bitmap
 * makes NativeAdrenoCpu::outsidePage() return false before reading the bounds. */
__attribute__((weak)) uint64_t vm_outside_first_phys;
__attribute__((weak)) uint64_t vm_outside_last_phys;
__attribute__((weak)) uint64_t *vm_outside_valid;

// ArmCpu.cpp declares this as a weak_import function pointer and replaces it with
// armcpuPlatformSleep() when PSCI is usable. A static kernel link still needs a
// definition; a null pointer makes the fast path decline (the `&hook` test).
__attribute__((weak)) void (*arm64_platform_sleep_hook)(int boot_cpu) = 0;

// offline-owner-systemos-mount.patch, kern_exec: native_owner_data_prepare() calls
// native_gpu_addon_prepare(), which tests native_ram_block_gpu_addon before calling it. The patch
// declares that symbol weak_import, and ld64 still refuses to leave a weak_import undefined in a
// static kernel link, so CONFIG_XNU_OWNER_DATA_MOUNT does not link until this name resolves.
// libRamBlock.a owns the real definition, but alioth leaves CONFIG_XNU_NATIVE_RAM_BLOCK unset: the
// Data mount reads the DarwinBoot RAMDisk through mdevlookup(0), not a virtio provider.
// The hook runs only on sheng-gpu-addon=1, which board.toml does not pass. Weak here, so
// selecting the RamBlock transport later keeps the real definition.
__attribute__((weak)) int native_ram_block_gpu_addon(const unsigned char **, unsigned long long *);
__attribute__((weak)) int native_ram_block_gpu_addon(const unsigned char **addon, unsigned long long *bytes)
{
	(void)addon;
	(void)bytes;
	return 0;
}

// GopFramebuffer's compositor-scanout path imports the UFS DPU window as weak_import, and a
// static kernel link refuses to leave a weak_import undefined. NativeUfs defines both; this board
// selects ShengUfs, so neither exists here. NativeLegacyDisplay.cpp:136 tests `&native_ufs_dpu_map`
// and `!(native_legacy_dpu_state >> 31)` before using either, so a zero state and a reporter that
// maps nothing make the path decline itself, which is the correct answer on a board whose DPU is
// not published. Weak, so a component that later defines the real symbols wins.
__attribute__((weak)) volatile uint32_t native_ufs_dpu_state;
__attribute__((weak)) uint32_t native_ufs_dpu_map(unsigned slot, const uint64_t *pages,
    unsigned count);
__attribute__((weak)) uint32_t native_ufs_dpu_map(unsigned slot, const uint64_t *pages,
    unsigned count)
{
	(void)slot;
	(void)pages;
	(void)count;
	return 0;
}

// BootProgress.c:1070 calls boot_log_tick() as a weak_import, and the official provider of that
// counter is package/BootLog.c (sheng 38,585 B / alioth 81,678 B), which our device repo does not ship.
// Same rule as the boot_progress_poll stub above: a static kernel link refuses an undefined weak_import,
// so the hook gets a no-op here; weak, so linking the real BootLog.c later wins without editing this file.
__attribute__((weak)) void boot_log_tick(unsigned now); 
__attribute__((weak)) void boot_log_tick(unsigned now) { (void)now; }

// libNativeLegacyDisplay.late.a: native_legacy_display_late_probe() starts by running the
// component probes that share its boot-thread slot. alioth ships them for real
// (package/KeyStoreProbe.cpp, HidInputProbe.cpp, TouchProbe.cpp, CpuFreqProbe.cpp,
// GpuPowerProbe.cpp, WifiProbe.cpp, AdspProbe.cpp, BatteryProbe.cpp, AudioProbe.cpp,
// ButtonsProbe.cpp, BacklightProbe.cpp); this board selects none of those components
// yet, so each hook is a weak no-op a later real definition wins over. Weak matters:
// the display archive is force-loaded into the same link.

__attribute__((weak)) void native_hid_input_probe(void);
__attribute__((weak)) void native_hid_input_probe(void)
{
}

__attribute__((weak)) void native_keystore_probe(void);
__attribute__((weak)) void native_keystore_probe(void)
{
}

__attribute__((weak)) void native_touch_probe(void);
__attribute__((weak)) void native_touch_probe(void)
{
}

__attribute__((weak)) void sheng_cpufreq_probe(void);
__attribute__((weak)) void sheng_cpufreq_probe(void)
{
}

__attribute__((weak)) void sheng_gpu_power_probe(void);
__attribute__((weak)) void sheng_gpu_power_probe(void)
{
}

// Configurations without the A650 archive still build the legacy display/USB diagnostics.
// An enabled archive must replace both of these with GpuProbe.cpp's strong definitions.
__attribute__((weak)) void native_gpu_probe(void);
__attribute__((weak)) void native_gpu_probe(void) {}
__attribute__((weak)) void native_gpu_log_status(void);
__attribute__((weak)) void native_gpu_log_status(void) {}

__attribute__((weak)) void sheng_wifi_probe(void);
__attribute__((weak)) void sheng_wifi_probe(void)
{
}

__attribute__((weak)) void sheng_adsp_probe(void);
__attribute__((weak)) void sheng_adsp_probe(void)
{
}

__attribute__((weak)) void sheng_battery_probe(void);
__attribute__((weak)) void sheng_battery_probe(void)
{
}

__attribute__((weak)) void sheng_audio_probe(void);
__attribute__((weak)) void sheng_audio_probe(void)
{
}

__attribute__((weak)) void sheng_buttons_probe(void);
__attribute__((weak)) void sheng_buttons_probe(void)
{
}

__attribute__((weak)) void sheng_backlight_probe(void);
__attribute__((weak)) void sheng_backlight_probe(void)
{
}

__attribute__((weak)) void sheng_dpu_probe(void);
__attribute__((weak)) void sheng_dpu_probe(void)
{
}

/* Novatek touch bring-up: no extracted firmware image for this panel yet (the controller runs its own
   flash image, so identification and frame reads still work), and no sheng-swipe synthetic input
   source. Both are optional in package/TouchProbe.cpp, which skips the download when the size is zero. */
__attribute__((weak)) const unsigned char native_touch_firmware[] = {0};
__attribute__((weak)) const unsigned int native_touch_firmware_size = 0;
__attribute__((weak)) volatile unsigned int native_hid_input_command = 0;

/* Physical-key sink for NativeHidInput. sheng's ButtonProbe.cpp provides it; this board's keys are
   handled in firmware and carry no XNU transport driver, so registering a sink is a no-op here. */
__attribute__((weak)) void native_buttons_set_sink(void (*sink)(void *), void *context);
__attribute__((weak)) void native_buttons_set_sink(void (*sink)(void *), void *context)
{
    (void)sink;
    (void)context;
}

// QcomXnuUsbDebug declares this weak_import at kernel/QcomXnuUsbDebug.c:128 and only asks
// whether the address is non-null before calling it. alioth and sheng implement it in
// package/BootReset.c, which maps the devicetree reboot-reason window and writes the
// bootloader cell before PSCI. This port has no BootReset.c, so this weak stub is the
// honest answer for the board: the reset path declines, qcom_usb_debug_control_reset_now
// prints "QCOM USB REBOOT refused: rc=01" through the CPU backlog and then falls through
// to the profile's platform_smc_reset(), which is the reset this board already uses.
__attribute__((weak)) int boot_reset_bootloader(char *text, unsigned cap);
__attribute__((weak)) int boot_reset_bootloader(char *text, unsigned cap)
{
	(void)text;
	(void)cap;
	return 1;
}

// NativeRamBlock treats releasing the packed loader seed as an optional optimization.
// The source kernel selected for this port has no ml_static_mfree_prepare export, and a
// static kernel link cannot leave its weak_import unresolved.  Returning false preserves
// the seed and makes the existing fallback path explicit.
__attribute__((weak)) int ml_static_mfree_prepare(uint64_t address, uint64_t bytes);
__attribute__((weak)) int ml_static_mfree_prepare(uint64_t address, uint64_t bytes)
{
	(void)address;
	(void)bytes;
	return 0;
}

// This NativeUfs feed provides durable FUA writes but predates the optional cached-write
// entry used by NativeRamBlock.  Conservatively implement that entry through the durable
// provider: it is slower than write-back but has strictly stronger persistence semantics.
extern int native_ufs_store_write(uint64_t rel, uint32_t blocks, const void *source);
__attribute__((weak)) int native_ufs_store_write_cached(uint64_t rel, uint32_t blocks,
    const void *source);
__attribute__((weak)) int native_ufs_store_write_cached(uint64_t rel, uint32_t blocks,
    const void *source)
{
	return native_ufs_store_write(rel, blocks, source);
}

// XNU_VERIFIED_ROOT_PROBE selects the authenticated NativeUfs build as well as an old,
// optional bsd_init self-test hook.  The current OS/SystemOS policy bundle has no legacy
// single-manifest sample fixture, and the payload does not pass offline-owner-root-check.
// Keep the unused compatibility hook linkable; root authentication itself remains in
// NativeUfs and libVerifiedRootProbe.a.
__attribute__((weak)) void native_verified_root_probe(void);
__attribute__((weak)) void native_verified_root_probe(void)
{
}
