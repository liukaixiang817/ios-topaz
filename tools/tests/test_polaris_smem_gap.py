"""Own SFPB page admission keeps namespace and CPU permission separate."""
import unittest
from tools.tests.test_polaris_mss_word_trace import ROOT, execute, function


class SmemGapTests(unittest.TestCase):
    def test_exact_page_profile_and_namespace_refusals(self):
        source = (ROOT/'shim/polaris/uefi-mss-resource-map.h').read_text()
        actual = '\n'.join(function(source, 'static inline int '+name+'(')
                           for name in ('pmrg_device_page', 'pmrg_efi_absent', 'pmrg_device_descriptor'))
        for enabled in (0, 1):
            with self.subTest(enabled=enabled):
                execute('#define EFI_XNU_MSS_SFPB_IO_AVAILABLE '+str(enabled)+'\n'+r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
struct efi_memory {uint32_t type,pad;uint64_t physical,virtual_address,pages,attributes;};
struct pwea_map {struct {uint64_t bytes,stride;}map;uint8_t data[256];};
struct pweh_result {struct pwea_map map;};
static uint64_t pwfi_le(const uint8_t*p,unsigned n){uint64_t x=0;for(unsigned i=0;i<n;i++)x|=(uint64_t)p[i]<<(8*i);return x;}
static void put(uint8_t*p,uint64_t x,unsigned n){for(unsigned i=0;i<n;i++)p[i]=(uint8_t)(x>>(8*i));}
'''+actual+r'''
int main(void){
 struct pweh_result h={.map.map={40,40}};
 struct efi_memory*d=(void*)h.map.data;d->type=7;d->physical=0x80000000;d->pages=1;
 uint8_t raw[80]={0};put(raw+24,0x1f40000,8);put(raw+32,0x1f47fff,8);
 assert(pmrg_device_page(0x1f43000)==EFI_XNU_MSS_SFPB_IO_AVAILABLE);
 assert(pmrg_device_descriptor(&h,0x1f43000,raw)==EFI_XNU_MSS_SFPB_IO_AVAILABLE);
 for(uint64_t page=0x1f3f000;page<=0x1f48000;page+=4096)if(page!=0x1f43000){
  assert(!pmrg_device_page(page)&&!pmrg_device_descriptor(&h,page,raw));
 }
 for(unsigned fault=0;fault<16;fault++){
  uint8_t q[80];memcpy(q,raw,80);struct pweh_result changed=h;
  if(fault<4)put(q+56,fault+1,4);
  if(fault==4)put(q+40,1,8);if(fault==5)put(q+40,UINT64_C(1)<<63,8);
  if(fault==6)put(q+48,1,8);if(fault==7)put(q+48,UINT64_C(1)<<63,8);
  if(fault==8)put(q+60,1,4);if(fault==9)put(q+64,1,8);if(fault==10)put(q+72,1,8);
  if(fault==11)put(q+24,0x1f43001,8);if(fault==12)put(q+32,0x1f43ffe,8);
  if(fault==13)changed.map.map.stride=0;if(fault==14)changed.map.map.bytes=0;
  if(fault==15)changed.map.map.bytes=sizeof(changed.map.data)+1;
  assert(!pmrg_device_descriptor(&changed,0x1f43000,q));
 }
 for(unsigned type=0;type<16;type++){
  struct pweh_result changed=h;struct efi_memory*x=(void*)changed.map.data;
  x->physical=0x1f43000;x->type=type;
  assert(!pmrg_device_descriptor(&changed,0x1f43000,raw));
 }
 const uint64_t old[]={0x4080000,0x4180000,0xb2e0000,0xc2b0000};
 for(unsigned n=0;n<4;n++){put(raw+24,old[n],8);put(raw+32,old[n]+4095,8);assert(pmrg_device_descriptor(&h,old[n],raw));}
 return 0;
}
''')


if __name__ == '__main__':
    unittest.main()
