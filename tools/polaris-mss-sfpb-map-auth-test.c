/* Complete auth/RMTFS composition with the enabled SFPB state layout.
 * This peer already supplies Device mappings; any publication is a failure. */
#define EFI_XNU_MSS_SFPB_IO_AVAILABLE 1
#define EFI_XNU_MSS_PAGE_MAP_AVAILABLE 1
#define POLARIS_MSS_PAGE_MAP_SOFTWARE_PEER 1
#include "polaris-mss-rmtfs-native-test.c"
static int pmbm_publish(struct pmbm_state*m){(void)m;CHECK(0);return 0;}
