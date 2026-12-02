/* Present a complete RGB565 game frame using the panel scaler's 1/16 steps. */
#pragma once

#include "aos_hal.h"

static inline bool aos_frame_present(int sw, int sh, const uint16_t *pixels, int width, int height)
{
    if (width <= 0 || height <= 0 || sw != aos_hal_screen_w() || sh != aos_hal_screen_h()) return false;
    uint16_t *back = aos_hal_display_back();
    if (!back) return false;
    /* the largest whole sixteenth, centred */
    int k = (sw * 16) / width;
    if ((sh * 16) / height < k) k = (sh * 16) / height;
    int dw = width * k / 16, dh = height * k / 16;
    int x = (sw - dw) / 2, y = (sh - dh) / 2;
    if (!aos_hal_display_blit_into_fit(back, x, y, dw, dh, pixels, width, height, width, false)) return false;
    /* At 3x the frame can leave a pixel at either edge. Panel buffers
     * circulate between the game and LVGL, so their old edge is visible. */
    static const uint16_t black[AOS_PANEL_H] __attribute__((aligned(64))) = {0};
    for (int col = 0; col < sw - dw; col++) {
        int px = col < x ? col : col + dw;
        if (!aos_hal_display_blit_into(back, px, 0, 1, sh, black)) return false;
    }
    for (int row = 0; row < sh - dh; row++) {
        int py = row < y ? row : row + dh;
        if (!aos_hal_display_blit_into(back, 0, py, sw, 1, black)) return false;
    }
    return aos_hal_display_flip(back);
}
