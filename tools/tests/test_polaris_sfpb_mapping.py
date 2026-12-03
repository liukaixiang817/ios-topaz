"""Terminal mapping selection must identify the new lock-page record."""
import unittest
from tools.tests.test_polaris_mss_word_trace import ROOT, execute, function


class SfpbMappingTests(unittest.TestCase):
    def test_actual_mapping_display_selects_latest_owned_attempt(self):
        source = (ROOT/'shim/polaris/uefi-xnu.c').read_text()
        block = function(source, '    if(s->boot.error==4&&(')
        for enabled in (0, 1):
            with self.subTest(enabled=enabled):
                execute('#define EFI_XNU_MSS_SFPB_IO_AVAILABLE '+str(enabled)+'\n'+r'''
#include <stdint.h>
#include <string.h>
#include <assert.h>
struct pmbm_state {
 struct {unsigned error,levels,stable;uint64_t ttbr,tcr,descriptor[4];}walk;
 struct {uint64_t read_par;}before[2],after[2],storage_AT;
 uint64_t entry,table;unsigned attempted,error,issued,returned,installed,complete,read_error;
};
struct parent {unsigned phase;struct {unsigned error;struct pmbm_state mapping,pdc_mapping,restart_mapping,sfpb_mapping;}boot;
 struct {struct {unsigned reason;}failure;}images;};
struct result {unsigned unused;};
static unsigned wifi_native_boot_phase=5,calls;static uint32_t rows[16][2];static const char*labels[16];
static void pwtg_line(struct result*r,unsigned i,const char*label,uint32_t a,uint32_t b)
{(void)r;assert(i<16);rows[i][0]=a;rows[i][1]=b;labels[i]=label;calls++;}
static void draw(struct result*r,const struct parent*s){
'''+block+r'''
}
int main(void){struct parent s={0},before;struct result r={0};
 for(unsigned error=3;error<=4;error++)for(unsigned mask=0;mask<16;mask++){
  memset(&s,0,sizeof(s));s.phase=16;s.boot.error=error;
  struct pmbm_state*m[]={&s.boot.mapping,&s.boot.pdc_mapping,&s.boot.restart_mapping,&s.boot.sfpb_mapping};
  unsigned selected=0,any=0;
  for(unsigned n=0;n<4;n++){
   m[n]->attempted=!!(mask&(1u<<n));m[n]->error=100+n;m[n]->walk.descriptor[3]=0x1234+n;
   if(m[n]->attempted&&(n<3||EFI_XNU_MSS_SFPB_IO_AVAILABLE)){any=1;selected=n;}
  }
  before=s;calls=0;draw(&r,&s);assert(!memcmp(&before,&s,sizeof(s)));
  if(error!=4||!any){assert(!calls);continue;}
  const char*names[]={"MSS PAGE HOLD","PDC PAGE HOLD","RESET PAGE HOLD","LOCK PAGE HOLD"};
  assert(calls==16&&!strcmp(labels[0],names[selected])&&rows[1][0]==100+selected);
  assert(rows[13][1]==(selected?0x1234+selected:0));
 }
 return 0;
}
''')


if __name__ == '__main__':
    unittest.main()
