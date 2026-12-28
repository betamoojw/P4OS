"""Check flight and pirate game frame coverage on both panel geometries."""
import unittest

from rv32_harness import ROOT, run_c


class VueloDisplay(unittest.TestCase):
    def test_all_qualities_fill_the_two_landscape_panels(self):
        for app, timer in [('vuelo', 'vr_now_us'), ('piratas', 'prr_now_us')]:
            with self.subTest(app=app):
                self.check_app(app, timer)

    def check_app(self, app, timer):
        source = (ROOT / f'apps/{app}/main/{app}.c').read_text(encoding='utf-8')
        shared = (ROOT / 'components/aos_hal/include/aos_scaled_frame.h').read_text(encoding='utf-8')
        helper = shared[shared.index('static inline bool aos_frame_present'):]
        dimension = source[source.index('static int render_dimension'):source.index(f'uint32_t {timer}')]
        present = source[source.index('static bool ppa_show'):source.index('static void present')]
        setter = 'va_quality' if app == 'vuelo' else 'pra_quality'
        start = source.index(f'void {setter}(')
        quality = source[start:source.index('\n}', start) + 2]
        run_c(self, '''
#include <stdint.h>
#include <stdbool.h>
#define VA_QUALITIES 3
#define PA_QUALITIES 3
#define AOS_PANEL_H 1280
typedef struct {
    int SW, SH, W, H, fw[1], fh[1]; uint16_t *fr[1];
    bool dev_640; struct { int quality; } cfg;
} app_t;
#define vt_build(...)
#define vh_layout(...)
#define prt_build(...)
#define prh_layout(...)
static uint16_t back;
static int sh, rect[5][4], count;
static int aos_hal_screen_w(void){return 1280;}
static int aos_hal_screen_h(void){return sh;}
static uint16_t *aos_hal_display_back(void){return &back;}
static bool add_rect(int x,int y,int w,int h){
    if(count>=5 || x<0 || y<0 || x+w>1280 || y+h>sh) return false;
    int *r=rect[count++]; r[0]=x; r[1]=y; r[2]=x+w; r[3]=y+h; return true;
}
static bool aos_hal_display_blit_into_fit(uint16_t *b,int x,int y,int w,int h,
        const uint16_t *src,int sw,int sh,int stride,bool be) {
    return stride == sw && !be && add_rect(x,y,w,h);
}
static bool aos_hal_display_blit_into(uint16_t *b,int x,int y,int w,int h,const uint16_t *src) {
    if(src[0] || src[w*h-1]) return false;
    return add_rect(x,y,w,h);
}
static bool aos_hal_display_flip(uint16_t *b){return b==&back;}
''' + helper + dimension + present + quality + f'\n#define set_quality {setter}\n' + '''
int test_main(void) {
    static const int heights[2][3]={{180,240,360},{200,266,400}};
    static const int widths[3]={320,426,640};
    for(int b=0; b<2; b++) for(int q=0; q<3; q++) {
        sh=b?800:720;
        app_t a={.SW=1280,.SH=sh};
        set_quality(&a,q);
        a.fw[0]=a.W; a.fh[0]=a.H;
        if(a.fw[0]!=widths[q] || a.fh[0]!=heights[b][q]) return 1;
        count=0;
        if(!ppa_show(&a,0) || rect[0][0]>1 || rect[0][1]>1) return 2;
        /* Every corner and edge midpoint is repainted, including the
         * one-pixel border where the PPA's integral scale cannot reach. */
        for(int iy=0; iy<3; iy++) for(int ix=0; ix<3; ix++) {
            int y=(sh-1)*iy/2, x=1279*ix/2, filled=0;
            for(int i=0; i<count; i++) filled |= x>=rect[i][0] && x<rect[i][2] && y>=rect[i][1] && y<rect[i][3];
            if(!filled) return 3;
        }
        a.dev_640=true;
        set_quality(&a,q);
        if(a.W!=640 || a.H!=sh/2 || a.cfg.quality!=q) return 4;
        a.SW=sh; a.SH=1280;
        if(ppa_show(&a,0)) return 5;
    }
    return 0;
}
''')
