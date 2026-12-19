"""Exercise the DLNA description parser with a local XML response."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOST_CC = os.environ.get('HOST_CC') or shutil.which('cc')
if not HOST_CC and os.name == 'nt':
    local = ROOT / 'build/toolchains/msys64/ucrt64/bin/gcc.exe'
    HOST_CC = str(local) if local.is_file() else None


@unittest.skipUnless(HOST_CC, 'requires a host C compiler')
class DlnaDescription(unittest.TestCase):
    def test_control_url_must_fit_completely(self):
        source = (ROOT / 'components/aos_hal/aos_netout_dlna.c').read_text(encoding='utf-8')
        parser = source[source.index('static bool tag_text('):source.index('/* XML-escaped')]
        harness = r'''
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct {
    char location[160], control[160];
    struct { char name[64]; bool usable; } pub;
} netout_dev_t;
static char xml[768];
static char *fetch(const char *method, const char *url, const char *headers,
                   const char *body, const char *ctype, int *status, int timeout_ms) {
    *status = 200;
    return strdup(xml);
}
''' + parser + r'''
static int check(const char *base, const char *ctl, const char *expected) {
    netout_dev_t d = {.location = "http://host/desc.xml"};
    snprintf(xml, sizeof xml, "<URLBase>%s</URLBase><service>"
             "<serviceType>urn:test:AVTransport:1</serviceType>"
             "<controlURL>%s</controlURL></service>", base, ctl);
    bool ok = netout_dlna_describe(&d);
    if (!expected) return ok || d.pub.usable || d.control[0];
    return !ok || !d.pub.usable || strcmp(d.control, expected);
}
int main(void) {
    if (check("", "play", "http://host/play")) return 1;
    if (check("http://host/", "/a&amp;b", "http://host/a&b")) return 2;
    if (check("http://host", "http://other/play", "http://other/play")) return 3;
    char url[162] = "http://host/";
    size_t start = strlen(url);
    memset(url + start, 'a', 159 - start);
    if (check("", url + start, url)) return 4;
    url[159] = 'a';
    if (check("", url + start, NULL)) return 5;
    if (check("", url, NULL)) return 6;
    if (check(url, "play", NULL)) return 7;
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / ('check.exe' if os.name == 'nt' else 'check')
            subprocess.run([HOST_CC, '-Os', '-x', 'c', '-', '-o', str(exe)],
                           input=harness, text=True, check=True)
            subprocess.run([str(exe)], check=True)
