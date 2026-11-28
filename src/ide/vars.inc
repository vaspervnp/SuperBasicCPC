; SuperBasic CPC IDE - variables

ide_top:        defs 2          ; the last free byte of base memory

; system.asm
t_page:         defs 1
t_rest:         defs 2

; text.asm
t_gap:          defs 2          ; the place after the lines before the cursor's
t_tail:         defs 2          ; the place of the first line after them
t_line:         defs 2          ; the number of the cursor's line, from 1
t_lines:        defs 2          ; how many lines there are

; tokens.asm
tk_sp:          defs 2
tk_text:        defs 2
tk_length:      defs 1
tk_state:       defs 1
tk_class:       defs 1

; screen.asm
sc_offset:      defs 2          ; where the firmware has the screen start
sc_row:         defs 1
sc_upto:        defs 1
sc_drawn:       defs 1
sc_used:        defs SC_ROWS    ; for each row, the cells that may not be blank
sc_wide:        defs 1          ; 1 in mode 1: 40 columns, colours
sc_hidden:       defs 1          ; the cells not on the screen: 48, or 24
sc_width:        defs 1          ; the columns: 80, or 40 (it follows sc_hidden)
sc_classes:     defs 2          ; for a row drawn in colours: the way of each character; or 0

; view.asm
v_top:          defs 2          ; the line on the top row
v_left:         defs 1          ; the column of the text at the left of the screen
v_message:      defs 2          ; a text for the status line, until the next key; or 0
vw_stop:        defs 1
vw_at:          defs 1
vw_number:      defs 2
vw_place:       defs 2
d_buf:          defs 256        ; a line as text, on its way to the screen

; edit.asm
e_buf:          defs 256        ; the cursor's line, as text
e_len:          defs 1
e_col:          defs 1          ; the cursor's column in it, from 0
e_want:         defs 1          ; the column the cursor keeps to when it moves up and down
e_dirty:        defs 1          ; the line was changed since it was opened
u_top:          defs 2          ; where the notes for CTRL-Z end
u_step:         defs 1          ; 1: the next note starts a step; 2: no more notes for this key
u_from:         defs 2
e_show:         defs 1          ; the line just left is to be drawn again
e_over:         defs 1          ; typing replaces
e_changed:      defs 1          ; the text was changed since it was saved
e_mark:         defs 2          ; the line a block is marked from, or 0
e_count:        defs 2
e_from:         defs 2

; files.asm
f_name:         defs 14         ; the file's name: a length byte, then up to 12 characters
f_ask:          defs 14
f_cut:          defs 1
f_skip:         defs 1
f_bad:          defs 1          ; the disc could not be read to the file's end
f_low:          defs 2          ; of a text read or written whole: the bytes below the window,
f_high:         defs 2          ; and those above it

; prompt.asm
p_question:     defs 2
p_answer:       defs 2
p_most:         defs 1

; tools.asm
c_end:          defs 2          ; the end of what is in the clipboard
c_lines:        defs 2          ; its lines
s_find:         defs 32         ; what is looked for: a length byte, then the characters
s_with:         defs 32         ; what replaces it
s_count:        defs 2
n_count:        defs 1
n_top:          defs 1
n_at:           defs 1
b_cut:          defs 1
hp_first:       defs 1          ; the card at the left of the screen
hp_col:         defs 1          ; the column a card is drawn from
hp_len:         defs 1          ; the characters of its row so far
hp_at:          defs 1          ; and the row (it follows hp_len)

; build.asm
bd_text:        defs 70         ; what there is to say: a length byte, then the words
bd_name:        defs 14         ; the file a program is built as
bd_what:        defs 32         ; the variable asked about
bd_first:       defs 2
bd_second:      defs 2
bd_ran:         defs 1          ; the program has run since it was compiled
s_message:      defs 24
