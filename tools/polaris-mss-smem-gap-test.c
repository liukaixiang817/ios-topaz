/* Own lock3 may be absent from Core GCD registration. Compose the actual
 * namespace and lock callers; privileged leaves remain SOFTWARE only. */
static void sfpb_gap_prepare(void);
struct pmni_translation;
static int sfpb_gap_translation(struct pmni_translation*);
#define PMSQ_TEST_PREPARE_EXTRA sfpb_gap_prepare
#define PMSL_TEST_TRANSLATE sfpb_gap_translation
#define PMSL_TEST_ENTRY registered_lock_suite
#include "polaris-mss-smem-lock-test.c"
static unsigned gap_enabled,gap_translation_fault;
static void sfpb_gap_prepare(void)
{
    if(!gap_enabled)return;
    uint8_t*first=image_heap+0x3000,*gap=image_heap+0x72000,*tail=image_heap+0x73000;
    uint64_t next=pwfi_le(first+8,8),end=pwfi_le(first+32,8);
    CHECK(!pwfi_le(first+24,8)&&end>0x1f47fff);
    memcpy(gap,first,80);memcpy(tail,first,80);
    put(first+8,(uintptr_t)gap+8,8);put(first+32,0x1f3ffff,8);
    put(gap+8,(uintptr_t)tail+8,8);put(gap+16,(uintptr_t)first+8,8);
    put(gap+24,0x1f40000,8);put(gap+32,0x1f47fff,8);
    put(gap+40,0,8);put(gap+48,0,8);put(gap+56,0,4);
    put(tail+8,next,8);put(tail+16,(uintptr_t)gap+8,8);put(tail+24,0x1f48000,8);put(tail+32,end,8);
    put((void*)(uintptr_t)(next+8),(uintptr_t)tail+8,8);
}
static int sfpb_gap_translation(struct pmni_translation*t)
{
    if(!gap_translation_fault)return -1;
    CHECK(t->page==PMSL_ADDRESS);t->saved=t->restored=0x123;
    t->read_par=t->write_par=t->page|0xb00;
    t->read_issued=t->read_returned=t->write_issued=t->write_returned=t->restore_issued=t->restore_returned=1;
    if(gap_translation_fault==1)t->read_par=t->write_par=t->page|0x201;
    if(gap_translation_fault==2)t->read_par=t->write_par=UINT64_C(0xff00000000000b80)|t->page;
    if(gap_translation_fault==3)t->write_par^=4096;
    if(gap_translation_fault==4)t->read_par=t->write_par=(t->page+4096)|0xb00;
    if(gap_translation_fault==5)t->restored++;
    return 1;
}
int main(int argc,char**argv)
{
    CHECK(!registered_lock_suite(argc,argv)); /* Original21 scenarios. */
    smem_test_open(argc,argv);gap_enabled=1;lock_setup();
    CHECK(pmsl_acquire(lock,sm)&&pmsl_held(lock));
    for(unsigned n=0;n<4;n++)if(n!=2)for(unsigned side=0;side<2;side++){
        const struct pmrg_target*t=&lock->record[n].target[side];
        CHECK(t->complete&&!t->descriptor.type&&!t->descriptor.capabilities&&!t->descriptor.attributes);
    }
    CHECK(pmsl_release(lock)&&lock->released&&!lock->held&&lock_writes==2&&lock_value==0);
    for(unsigned busy=1;busy<=2;busy++){
        lock_setup();lock_value=busy;CHECK(!pmsl_acquire(lock,sm)&&lock->busy&&lock_reads==1&&!lock_writes);
        CHECK(!pmsl_release(lock)&&lock_value==busy&&!lock_writes);
    }
    lock_setup();lock_race=1;CHECK(!pmsl_acquire(lock,sm)&&lock->unknown&&lock_value==2&&lock_writes==1);
    CHECK(!pmsl_release(lock)&&lock_value==2&&lock_writes==1);
    for(gap_translation_fault=1;gap_translation_fault<=5;gap_translation_fault++){
        lock_setup();CHECK(!pmsl_acquire(lock,sm)&&lock->unknown&&lock->record[0].target[0].complete);
        CHECK(!lock->record[0].native.issued&&!lock_reads&&!lock_writes&&!lock_calls);
    }
    gap_translation_fault=0;lock_setup();
    put(image_heap+0x72000+48,1,8);
    CHECK(!pmsl_acquire(lock,sm)&&resource_map->error==5&&!lock_calls);
    smem_test_close();printf("PASS %u SMEM lock checks / %u scenarios, including10 gap scenarios; SOFTWARE only\n",checks,lock_scenarios);return 0;
}
