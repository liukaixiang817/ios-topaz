/* Execute the real RMTFS/owner seal over their real layouts. Protect the whole
 * descriptor granule, including its tail, throughout both implementations.
 * No original firmware service or phone target is called or mapped. */
#define PMTF_TEST_ENTRY unused_rmtfs_suite
#include "polaris-mss-rmtfs-native-test.c"
#include <time.h>

static void reference_seal(struct pmtf_state*s,const void*out,size_t bytes,uint8_t digest[32])
{
    struct pwfi_sha256 h;pwfi_init(&h);uintptr_t from=(uintptr_t)out,end=from+bytes;
    for(size_t n=0;n<sizeof(*s);n++){
        if((n>=PMSN_ASSIGNMENT_RAW&&n<sizeof(struct pmsn_assignment))||
           (n>=offsetof(struct pmtf_state,service)&&n<offsetof(struct pmtf_state,service)+8))continue;
        uintptr_t p=(uintptr_t)s+n;if(p>=from&&p<end)continue;pwfi_byte(&h,*(const uint8_t*)p);
    }pwfi_final(&h,digest);
}
static void compare(struct pmtf_state*s,uintptr_t out,size_t bytes)
{
    uint8_t old[32],now[32];reference_seal(s,(void*)out,bytes,old);pmtf_seal(s,(void*)out,bytes,now);
    CHECK(!memcmp(old,now,32));
}
int main(void)
{
    host_page=(size_t)sysconf(_SC_PAGESIZE);CHECK(host_page<=16384&&16384%host_page==0);
    struct pmtf_state*s;struct pmsc_owner*o;
    CHECK(!posix_memalign((void**)&s,16384,sizeof(*s))&&!posix_memalign((void**)&o,16384,sizeof(*o)));
    for(size_t n=0;n<sizeof(*s);n++)((uint8_t*)s)[n]=(uint8_t)(n*29+(n>>8));
    for(size_t n=0;n<sizeof(*o);n++)((uint8_t*)o)[n]=(uint8_t)(n*13+(n>>7));
    CHECK(!mprotect(&s->assignment.page,16384,PROT_NONE));
    const size_t edges[]={0,1,63,64,PMSN_ASSIGNMENT_RAW-1,PMSN_ASSIGNMENT_RAW,
        sizeof(struct pmsn_assignment)-1,sizeof(struct pmsn_assignment),
        offsetof(struct pmtf_state,service)-1,offsetof(struct pmtf_state,service),
        offsetof(struct pmtf_state,service)+8,sizeof(*s)-1,sizeof(*s)};
    const size_t lengths[]={0,1,7,8,31,32,63,64,65,4096,16384,sizeof(*s)};
    compare(s,0,0);compare(s,UINTPTR_MAX-3,8);
    for(unsigned i=0;i<sizeof(edges)/sizeof(edges[0]);i++)for(unsigned j=0;j<sizeof(lengths)/sizeof(lengths[0]);j++)
        compare(s,(uintptr_t)s+edges[i],lengths[j]);
    uint32_t random=0x845;
    for(unsigned i=0;i<256;i++){
        random=random*1664525u+1013904223u;size_t at=random%sizeof(*s);
        random=random*1664525u+1013904223u;compare(s,(uintptr_t)s+at,random%(sizeof(*s)+1));
    }
    uint8_t before[32],after[32],old[32];
    pmtf_seal(s,0,0,before);s->service^=UINT64_C(0x123456789abcdef0);pmtf_seal(s,0,0,after);CHECK(!memcmp(before,after,32));
    s->zero[511].reserved^=1;pmtf_seal(s,0,0,after);CHECK(memcmp(before,after,32));s->zero[511].reserved^=1;
    for(size_t at=0;at<=sizeof(*o);at+=4093){
        pmsc_seal(o,(uint8_t*)o+at,113,old);pmtf_owner_seal(o,(uint8_t*)o+at,113,after);CHECK(!memcmp(old,after,32));
    }
    pmtf_seal(s,0,0,after);
    printf("LAYOUT %zu %u %zu %zu\nSHA256 ",sizeof(*s),(unsigned)PMSN_ASSIGNMENT_RAW,
        sizeof(struct pmsn_assignment),offsetof(struct pmtf_state,service));
    for(unsigned i=0;i<32;i++)printf("%02x",after[i]);printf("\n");
    clock_t begin=clock();
    for(unsigned i=0;i<64;i++){s->zero[0].reserved^=i;reference_seal(s,0,0,old);}
    clock_t middle=clock();
    for(unsigned i=0;i<64;i++){s->zero[0].reserved^=i;pmtf_seal(s,0,0,after);}
    clock_t end=clock();CHECK(!memcmp(old,after,32));
    printf("HOST_ONLY reference_seconds=%.6f fast_seconds=%.6f\n",(double)(middle-begin)/CLOCKS_PER_SEC,(double)(end-middle)/CLOCKS_PER_SEC);
    CHECK(!mprotect(&s->assignment.page,16384,PROT_READ|PROT_WRITE));free(s);free(o);
    printf("PASS %u real-layout seal checks; forbidden descriptor stayed inaccessible\n",checks);return 0;
}
