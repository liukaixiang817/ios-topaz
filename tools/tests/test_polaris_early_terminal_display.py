"""Run the actual terminal display dispatch for pre-native and native failures."""
from pathlib import Path
import re
import unittest

from tools.tests.test_polaris_mss_word_trace import execute, function

ROOT = Path(__file__).resolve().parents[2]


class EarlyTerminalDisplayTests(unittest.TestCase):
    def test_actual_terminal_selects_the_initialized_diagnostic(self):
        source = (ROOT / 'shim/polaris/uefi-xnu.c').read_text()
        actual = function(source, '__attribute__((noreturn)) static void power_unknown_hold(void)')
        # CPU instructions are the only substituted leaves. Keep the real
        # publication, diagnostic selection, and unconditional terminal exit.
        actual = re.sub(r'__asm__ volatile\([^\n]+\);', 'arch_calls++;', actual)
        self.assertNotIn('__asm__', actual)
        actual = actual.replace('for(;;)arch_calls++;', 'longjmp(stopped,1);')
        self.assertIn('longjmp(stopped,1);', actual)
        peer = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <setjmp.h>
#define EFI_XNU_WIFI_NATIVE_FAULT_HOLD 1
#define EFI_XNU_WIFI_TERMINAL_GOP_DIAGNOSTICS 1
#define EFI_XNU_WIFI_FIRMWARE_DIAGNOSTIC_ONLY 1
#define EFI_XNU_WIFI_AUTH_METADATA_CHECKPOINT 10
#define EFI_XNU_WIFI_EARLY_MEMORY_AVAILABLE 1
#define EFI_XNU_WIFI_NATIVE_MEMORY_AVAILABLE 1
#define EFI_XNU_MSS_MEMORY_AVAILABLE 1
#define EFI_XNU_MSS_STAGING_AVAILABLE 1
#define EFI_XNU_MSS_MBA_SHARE_AVAILABLE 1
#define EFI_XNU_MSS_MODEM_NORMAL_NC 1
#define EFI_XNU_WIFI_NATIVE_RUNTIME_AVAILABLE 1
static unsigned wifi_native_boot_phase,wifi_native_memory_stage,wln_cpu_on_issued;
static unsigned mss_retained_attempted,mss_retained_ok,draws,selected,arch_calls,published,logs;
static struct {unsigned unknown,cpu_held;} mss_mba_share;
static struct {unsigned unknown;} mss_stage,mss_modem_mapping;
static struct {unsigned unknown;struct {unsigned unknown;}memory;} mss_memory,early_wifi_memory;
static struct {uint64_t words[4];} power_hold_raw;
static jmp_buf stopped;
static int wifi_native_fault_publish(unsigned force){assert(force==1&&arch_calls==3&&!logs&&!draws);published++;return 0;}
static void ram_text(const char*s){(void)s;assert(published==1&&!draws);logs++;}
static void ram_hex(const void*p,size_t n){assert(p==&power_hold_raw&&n==sizeof(power_hold_raw)&&published==1&&!draws);logs++;}
static void draw(unsigned n){assert(arch_calls==3&&published==1&&logs==3);draws++;selected=n;}
static void wifi_native_startup_gop_evidence(void){draw(1);}
static void wifi_native_memory_gop_evidence(void){draw(2);}
static void mss_memory_gop_evidence(void){draw(3);}
static void early_wifi_gop_evidence(void){draw(4);}
static void terminal_gop_evidence(void){draw(5);}
'''
        main = r'''
int main(void){
 unsigned cases=0;
 for(unsigned phase=0;phase<=10;phase++)for(unsigned memory=0;memory<=5;memory++)
 for(unsigned flags=0;flags<512;flags++){
  wifi_native_boot_phase=phase;wifi_native_memory_stage=memory;wln_cpu_on_issued=0;
  mss_mba_share.unknown=flags&1;mss_mba_share.cpu_held=!!(flags&2);
  mss_stage.unknown=!!(flags&4);mss_memory.unknown=!!(flags&8);
  mss_memory.memory.unknown=!!(flags&16);mss_retained_attempted=!!(flags&32);mss_retained_ok=0;
  mss_modem_mapping.unknown=!!(flags&64);early_wifi_memory.unknown=!!(flags&128);
  early_wifi_memory.memory.unknown=!!(flags&256);
  unsigned expected=memory>=1&&memory<=4?2:flags&127?3:flags&384?4:phase>=4?1:5;
#if EFI_XNU_WIFI_AUTH_METADATA_CHECKPOINT>=8
  if(phase>=4)expected=1;
#endif
  draws=selected=arch_calls=published=logs=0;
  if(!setjmp(stopped))power_unknown_hold();
  assert(draws==1&&selected==expected&&published==1&&logs==3);cases++;
 }
 return cases==33792?0:1;
}
'''
        for checkpoint in (1, 8, 9, 10):
            with self.subTest(checkpoint=checkpoint):
                execute(peer.replace('EFI_XNU_WIFI_AUTH_METADATA_CHECKPOINT 10',
                                     f'EFI_XNU_WIFI_AUTH_METADATA_CHECKPOINT {checkpoint}') + actual + main)


if __name__ == '__main__':
    unittest.main()
