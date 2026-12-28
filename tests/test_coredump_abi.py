"""An ABI 101 app calls the boot check without providing any output pointers."""
import unittest

from rv32_harness import ROOT, run_c


class CoredumpABI(unittest.TestCase):
    def test_legacy_boot_check_passes_no_outputs(self):
        for name in ('components/aos_hal/aos_coredump_p4.c', 'sim/hal_sim.c'):
            with self.subTest(platform=name):
                source = (ROOT / name).read_text(encoding='utf-8')
                begin = source.index('bool aos_hal_coredump_boot_check(void)')
                wrapper = source[begin:source.index('\n}', begin) + 2]
                run_c(self, '#include "aos_hal.h"\n' + wrapper + r'''
bool aos_hal_coredump_boot_check_ex(bool *is_new, bool *undated) {
    return !is_new && !undated;
}
int test_main(void) {
    bool (*legacy)(void) = aos_hal_coredump_boot_check;
    return legacy() ? 0 : 1;
}
''', '-DAOS_SIM', '-I' + str(ROOT / 'components/aos_hal/include'),
                     '-I' + str(ROOT / 'components/aos_board/include'))
