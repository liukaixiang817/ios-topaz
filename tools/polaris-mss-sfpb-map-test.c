/* Exact own lock3 missing-L3 publication, composed with the real MBA owner.
 * Other511 leaves are preserved. All privileged operations are SOFTWARE. */
struct pmni_translation;
static int sfpb_map_at(struct pmni_translation*);
#define EFI_XNU_MSS_SFPB_IO_AVAILABLE 1
#define PMBM_TEST_AT_EXTRA sfpb_map_at
#define PMBM_TEST_ENTRY original_page_map_suite
#include "polaris-mss-page-map-test.c"
static unsigned sfpb_active,sfpb_fault;
static int sfpb_map_at(struct pmni_translation*t)
{
    if(t->page!=UINT64_C(0x1f43000))return sfpb_active!=0;
    if(!sfpb_active||sfpb_fault==14)return 1; /* Already Device-mapped. */
    if(!boot_owner->sfpb_mapping.installed){
        t->read_par=t->write_par=0x80f;
        if(sfpb_fault==8)t->restored++;
        if(sfpb_fault==9)t->read_returned=0;
        if(sfpb_fault==16){image_fault=9;image_trigger=image_ats+1;}
    }else if(sfpb_fault==7)t->write_par^=4096;
    return 1;
}
int main(int argc,char**argv)
{
    CHECK(!original_page_map_suite(argc,argv));
    aop_test_open(argc,argv);sfpb_active=1;unsigned cases=0;
    for(sfpb_fault=0;sfpb_fault<=16;sfpb_fault++){
        map_setup(0,3);map_fault=sfpb_fault==6?5:sfpb_fault==15?18:0;
        const uint64_t base=UINT64_C(0x1f43000);unsigned index=(unsigned)((base>>12)&511);
        uintptr_t leaf=table_base+(sfpb_fault==11?0x20000:0x4000);
        uintptr_t slot=table_base+8192+((base>>21)&511)*8;
        uint64_t expected[512];for(unsigned n=0;n<512;n++)expected[n]=n==index?0:UINT64_C(0x80000703)+n*4096;
        if(sfpb_fault==1)expected[index]=2;
        if(sfpb_fault==2)expected[index]=(base+4096)|PMBM_LEAF_FLAGS;
        if(sfpb_fault==3)expected[index]=base|PMBM_LEAF_FLAGS;
        for(unsigned n=0;n<512;n++)put((void*)(leaf+8*n),expected[n],8);
        put((void*)slot,leaf+3,8);
        if(sfpb_fault==4)put((void*)slot,(leaf+3)|(UINT64_C(1)<<59),8);
        if(sfpb_fault==5)put((void*)slot,0,8); /* No L2-table allocation for SFPB. */
        if(sfpb_fault==10)put((void*)slot,table_base+3,8);
        int ok=pmbn_begin(boot_owner,boot_records,aop_owner);struct pmbm_state*m=&boot_owner->sfpb_mapping;
        if(sfpb_fault==0||sfpb_fault==12||sfpb_fault==13||sfpb_fault==14){
            CHECK(ok&&m->complete&&!m->error&&pmbm_current(m)&&publishes==(sfpb_fault!=14));
            if(sfpb_fault!=14)CHECK(m->level==3&&m->installed&&m->table==leaf&&m->entry==leaf+index*8);
            if(sfpb_fault==12){put((void*)(leaf+index*8),0,8);CHECK(!pmbm_current(m)&&!pmbn_live(boot_owner)&&!boot_drive()&&!boot_calls);}
            else if(sfpb_fault==13){put((void*)slot,0,8);CHECK(!pmbm_current(m)&&!pmbn_live(boot_owner)&&!boot_drive()&&!boot_calls);}
            else CHECK(boot_drive()&&pmbn_current(boot_owner)&&boot_calls);
        }else{
            CHECK(!ok&&boot_owner->error==4&&!boot_calls&&!m->complete);
            CHECK(publishes==(sfpb_fault==6||sfpb_fault==7||sfpb_fault==15));
            CHECK(m->installed==(sfpb_fault==7||sfpb_fault==15));
            CHECK(!pmbn_begin(boot_owner,boot_records,aop_owner)&&!boot_drive()&&!boot_calls);
        }
        for(unsigned n=0;n<512;n++)if(n!=index)CHECK(*(uint64_t*)(leaf+8*n)==expected[n]);
        cases++;
    }
    CHECK(!pmbm_pages(0x1f42000)&&!pmbm_pages(0x1f44000)&&!pmbm_leaf(0x1f42000,322));
    aop_test_close();printf("PASS %u SFPB L3 scenarios / %u cumulative checks; no adjacent leaf writes; SOFTWARE only\n",cases,checks);return 0;
}
