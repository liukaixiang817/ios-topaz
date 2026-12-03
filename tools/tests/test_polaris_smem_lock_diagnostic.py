"""Execute actual SMEM lock GOP projection with no hardware/target API."""
import unittest

from tools.tests.test_polaris_mss_word_trace import ROOT, execute, function


class SmemLockDiagnosticTests(unittest.TestCase):
    def test_actual_saved_records_are_bounded_and_not_modified(self):
        actual = function((ROOT/'shim/polaris/uefi-xnu.c').read_text(),
                          'static void wifi_native_smem_lock_diagnostic_lines(')
        execute(r'''
#include <stdint.h>
#include <assert.h>
#include <string.h>
#define PWNS_LOCK 23
#define PWNS_UNLOCK 26
#define PMSL_RECORDS 8
#define PMSL_ADDRESS UINT64_C(0x1f43000)
#define PMRG_NODES 512
static uint64_t pwfi_le(const uint8_t*p,unsigned n){uint64_t x=0;for(unsigned i=0;i<n;i++)x|=(uint64_t)p[i]<<(8*i);return x;}
static void put(uint8_t*p,uint64_t x,unsigned n){for(unsigned i=0;i<n;i++)p[i]=(uint8_t)(x>>(8*i));}
struct arch {uint64_t ticks;};
struct pmni_result {struct {uint64_t address;unsigned kind;}command;struct arch before;
 struct {uint64_t read_par,write_par;}AT;unsigned attempted,unknown,error,issued,returned,value,complete;};
struct pmrg_target {uint64_t page;unsigned complete,index,attempted;};
struct pmsl_delivery {struct pmrg_target target[2];struct arch opening;struct pmni_result native;};
struct pmsl_lock {struct pmsl_delivery record[PMSL_RECORDS];unsigned attempted,unknown,error,busy,held,released,events,pending;};
struct pwns_parent {unsigned phase;struct pmsl_lock lock;struct {unsigned complete,error;}smem,rmtfs;
 struct {unsigned error,held;}owner;struct {struct {unsigned nodes;struct {uint8_t raw[80];}node[512];}pass[2];unsigned error;}map;};
struct pwtg_result {unsigned unused;};
static unsigned calls;static uint32_t rows[16][2];static const char*labels[16];
static void pwtg_line(struct pwtg_result*r,unsigned row,const char*label,uint32_t a,uint32_t b)
{(void)r;assert(row<16);rows[row][0]=a;rows[row][1]=b;labels[row]=label;calls++;}
''' + actual + r'''
static uint64_t value(unsigned row){return (uint64_t)rows[row][0]<<32|rows[row][1];}
int main(void){
 struct pwtg_result r={0};struct pwns_parent s={0},before;
 unsigned counts[]={0,1,3,4,8,9,UINT32_MAX};
 for(unsigned phase=0;phase<=46;phase++)for(unsigned event=0;event<7;event++)
 for(unsigned error=0;error<=7;error++){
  memset(&s,0,sizeof(s));s.phase=phase;s.lock.events=counts[event];s.lock.error=error;
  s.rmtfs.complete=s.smem.complete=s.owner.held=1;
  s.map.pass[1].nodes=2;put(s.map.pass[1].node[1].raw+24,PMSL_ADDRESS,8);
  put(s.map.pass[1].node[1].raw+32,PMSL_ADDRESS+4095,8);
  for(unsigned k=0;k<8;k++){
   s.lock.record[k].opening.ticks=100+k;
   s.lock.record[k].native=(struct pmni_result){.command={0x1f43000,1},.before={200+2*k},
    .AT={UINT64_C(0x4400000001f43b00),UINT64_C(0x4400000001f43b00)},
    .attempted=1,.error=3,.issued=0,.returned=0,.value=k+10};
   s.lock.record[k].target[0].complete=1;
   s.lock.record[k].target[0].attempted=1;s.lock.record[k].target[0].page=PMSL_ADDRESS;
   s.lock.record[k].target[0].index=1;
  }
  before=s;calls=0;wifi_native_smem_lock_diagnostic_lines(&r,&s);
  assert(!memcmp(&before,&s,sizeof(s)));
  if(phase!=23&&phase!=26){assert(!calls);continue;}
  unsigned valid=counts[event]>0&&counts[event]<=8,k=valid?counts[event]-1:0;
  assert(calls==16&&!strcmp(labels[0],"SMEM LOCK HOLD")&&rows[0][0]==error&&rows[0][1]==phase);
  assert(rows[3][0]==(valid?0:UINT32_MAX)&&rows[3][1]==0);
  assert(value(11)==(valid?0:UINT64_MAX)&&value(12)==value(11));
  assert(rows[4][0]==(valid?3:0)&&rows[6][1]==(valid?k+10:0));
  assert(value(7)==(valid?0x1f43000:0)&&value(8)==(valid?100+k:UINT64_MAX));
  assert(value(9)==(valid?UINT64_C(0x4400000001f43b00):0)&&value(10)==value(9));
  assert(rows[13][0]==1&&rows[14][0]==1&&rows[15][1]==1);
 }
 s.phase=23;s.lock.events=1;
 for(unsigned variant=0;variant<3;variant++){
  s.lock.record[0].opening.ticks=variant==0?0:100;
  s.lock.record[0].native.before.ticks=variant==1?99:110;
  s.lock.record[0].native.attempted=variant==2?0:1;
  calls=0;wifi_native_smem_lock_diagnostic_lines(&r,&s);assert(calls==16&&value(8)==UINT64_MAX);
 }
 before=s;
 for(unsigned fault=0;fault<6;fault++){
  s=before;
  if(fault==0)s.map.pass[1].nodes=513;
  if(fault==1)s.lock.record[0].target[0].index=UINT32_MAX;
  if(fault==2)s.lock.record[0].target[0].attempted=0;
  if(fault==3)s.lock.record[0].target[0].page+=4096;
  if(fault==4)put(s.map.pass[1].node[1].raw+24,PMSL_ADDRESS+1,8);
  if(fault==5)put(s.map.pass[1].node[1].raw+32,PMSL_ADDRESS+4094,8);
  calls=0;wifi_native_smem_lock_diagnostic_lines(&r,&s);
  assert(calls==16&&rows[3][0]==UINT32_MAX&&value(11)==UINT64_MAX&&value(12)==UINT64_MAX);
 }
 return 0;
}
''')


if __name__ == '__main__':
    unittest.main()
