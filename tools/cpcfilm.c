// The headless CPC of ~/cpcemu (floooh/chips), with one function more: a
// key of the CPC's keyboard can be given a code of its own. tools/lessonvideo.py
// gives codes to the keys ~/cpcemu has none for: TAB, COPY, and the cursor
// keys and the letters with SHIFT or CTRL.
//
//     gcc -O2 -shared -fPIC -I$HOME/cpcemu -o build/film/libcpcfilm.so tools/cpcfilm.c
#include "cpcheadless.c"

void cpcemu_register_key(void* h, int code, int col, int line, int mods) {
    kbd_register_key(&((emu_t*)h)->cpc.kbd, code, col, line, mods);
}

// Another disc in the drive, as a hand changes it: the motor goes on as it
// was (chips stops it when a disc comes out, and AMSDOS, which thinks it is
// still running, would find the drive not ready).
bool cpcemu_change_disc(void* h, const uint8_t* data, size_t size) {
    emu_t* e = (emu_t*)h;
    bool motor = e->cpc.fdd.motor_on;
    bool done = cpcemu_insert_disc(h, data, size);
    e->cpc.fdd.motor_on = motor;
    return done;
}
