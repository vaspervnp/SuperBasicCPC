# SuperBasic CPC build
#   make          assemble build/sb.dsk
#   make run      boot it in Caprice32 (RUN"SB")
#   make shot     boot it headless and save a screenshot in build/shots
#   make ide      build/sbide.dsk: the editor and the compiler, with the
#                 examples as text
#   make run-ide  boot it in Caprice32; make shot-ide for a screenshot
#   make release  build/superbasic.dsk, the disc that is given out: the
#                 editor's disc with the three games built and the benchmark
#   make tracker  build/sbtrack.dsk, the second disc: the tracker (RUN"TRACKER),
#                 a tune made with it, and a program that plays the tune
#   make sprites  build/sbsprite.dsk, the third disc: the sprite and map
#                 editor (RUN"SPRITES), pictures and a map made with it,
#                 and a program that shows them
#   make hear     that disc's tune played in Caprice32, its sound recorded:
#                 build/demo_tune.wav to listen to, and the notes measured
#   make test     the runtime, compiled programs, the editor and the compiler in a Z80
#                 emulator; the documents that are checked against the code
#   make test-packed  the same, every program started from the file f9 writes of it
#   make costs    T-states of the runtime routines
#   make tokens   write the keyword table of docs/TOKENS.md from src/tokens.def
#   make probe    the memory experiments of docs/MEMORY.md: build/probe.dsk
#                 run headless three ways, one screenshot each
#   make bench    bench/bench.sb and bench/bench.bas run in Caprice32, a
#                 screenshot of each with its times (docs/BENCHMARKS.md)
#   make trouble  the editor on discs that are full or cannot be read, in
#                 Caprice32: a screenshot of each case in build/shots/trouble
#   make clean
#
# Tools: RASM, iDSK, Python 3 with the z80 package, Caprice32 (snap).
# Disc images are Extended DSK (tools/dsk_ext.py completes what iDSK writes).

RASM    ?= rasm
IDSK    ?= iDSK
PYTHON  ?= python3
CAP32   ?= caprice32.launcher

BUILD   := build
DSK     := $(BUILD)/sb.dsk
SHOTS   := $(abspath $(BUILD))/shots
SHOT_TIMEOUT ?= 600
SHOT_KEYS    ?= 300

.PHONY: all run shot test test-packed costs tokens probe bench clean ide run-ide shot-ide trouble release run-release \
	tracker run-tracker hear sprites run-sprites
all: $(DSK) ide release tracker sprites

# $(call asm,source,binary,symbols[,more options])
define asm
	@mkdir -p $(dir $(2))
	@$(RASM) $(1) -I src -eo -ob $(2) -os $(3) -s $(4) > $(2).log || { cat $(2).log; exit 1; }
endef

# $(call shot,disc,line typed,folder under build/shots[,delay])
define shot
	@rm -rf $(SHOTS)/$(3)
	snap run --shell caprice32.launcher -c "SB_TIMEOUT=$(SHOT_TIMEOUT) SB_DSK=$(abspath $(1)) SB_TYPE='$(2)' SB_SHOTS=$(SHOTS)/$(3) bash $(abspath tools/cap32_shot.sh) $(4)" > /dev/null 2>&1 || true
	@ls $(SHOTS)/$(3)/*.png
endef

# --- the runtime library and the disc ----------------------------------------

RUNTIME_SRC := $(wildcard src/runtime/*.asm src/runtime/*.inc) src/firmware.inc
RUNTIME     := $(BUILD)/runtime/runtime.bin

$(RUNTIME): $(RUNTIME_SRC)
	$(call asm,src/runtime/runtime.asm,$@,$(BUILD)/runtime/runtime.sym)

# Which parts of the runtime each entry of its jump table needs: for what
# builds a program's file (tools/sbpack.py, src/compiler/pack.asm).
PARTS := $(BUILD)/gen/parts.inc

$(PARTS): $(RUNTIME) tools/sbparts.py
	@mkdir -p $(dir $@)
	$(PYTHON) tools/sbparts.py $(BUILD)/runtime $(BUILD)/runtime/runtime.parts $@

# The compiler: SOURCE.sb -> the runtime at #0100 and the program at #2400.
SBC     := $(PYTHON) tools/sbc.py
SBC_SRC := tools/sbc.py tools/sbcompiler.py tools/sbtokens.py tools/sbpack.py tools/sbtext.py src/tokens.def $(PARTS)

# SB.BIN, the program on the disc. Another one: make PROGRAM=examples/x.sb
PROGRAM ?= examples/starcatch.sb
$(BUILD)/SB.BIN: $(PROGRAM) $(BUILD)/program $(RUNTIME) $(SBC_SRC)
	$(SBC) $(PROGRAM) -o $@ --listing $(BUILD)/sb.lst

# The name of the program the disc was last built from: written anew only
# when PROGRAM names another, and then the disc is built again.
$(BUILD)/program: FORCE
	@mkdir -p $(BUILD)
	@echo '$(PROGRAM)' | cmp -s - $@ || echo '$(PROGRAM)' > $@

.PHONY: FORCE
FORCE:

$(DSK): $(BUILD)/SB.BIN tools/dsk_ext.py
	@rm -f $@
	$(IDSK) $@ -n > /dev/null 2>&1
	$(IDSK) $@ -i $(BUILD)/SB.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(PYTHON) -I tools/dsk_ext.py --fit $@

run: $(DSK)
	$(CAP32) -a 'run"sb\n' $(abspath $(DSK))

shot: $(DSK)
	$(call shot,$(DSK),run\"sb,sb)

# --- the IDE ------------------------------------------------------------------
#
# build/sbide.dsk: RUN"SB starts the loader, which loads the runtime, the
# editor and the compiler. The examples are on the disc as text, to load in
# the editor.

IDE      := $(BUILD)/ide/ide.bin
IDE_DSK  := $(BUILD)/sbide.dsk
IDE_DISC := $(BUILD)/ide/disc
KEYWORDS := $(BUILD)/gen/keywords.inc
HELP     := $(BUILD)/gen/help.inc
COMPILER := $(BUILD)/compiler/compiler.bin
TOKENS   := $(BUILD)/gen/tokens.inc
ENTRIES  := $(BUILD)/gen/entries.inc

$(KEYWORDS): src/tokens.def tools/sbtokens.py
	@mkdir -p $(dir $@)
	$(PYTHON) tools/sbtokens.py --asm > $@

$(HELP): src/ide/help.txt tools/sbhelp.py
	@mkdir -p $(dir $@)
	$(PYTHON) tools/sbhelp.py src/ide/help.txt > $@

$(IDE): $(wildcard src/ide/*.asm src/ide/*.inc) src/firmware.inc $(KEYWORDS) $(ENTRIES) $(HELP)
	$(call asm,src/ide/ide.asm,$@,$(BUILD)/ide/ide.sym,-I $(BUILD)/gen)

# The compiler: extra page 1. It has the tokens and the runtime's entries
# as names, written from where they are defined.

$(TOKENS): src/tokens.def tools/sbtokens.py
	@mkdir -p $(dir $@)
	$(PYTHON) tools/sbtokens.py --equ > $@

$(ENTRIES): $(RUNTIME) tools/sbsyms.py
	@mkdir -p $(dir $@)
	$(PYTHON) tools/sbsyms.py $(BUILD)/runtime/runtime.sym SB_ > $@

$(COMPILER): $(wildcard src/compiler/*.asm) src/ide/shared.inc src/ide/textio.asm src/firmware.inc $(TOKENS) $(ENTRIES) $(PARTS)
	$(call asm,src/compiler/compiler.asm,$@,$(BUILD)/compiler/compiler.sym,-I $(BUILD)/gen)

$(BUILD)/ide/loader.bin: src/ide/loader.asm src/firmware.inc
	$(call asm,src/ide/loader.asm,$@,$(BUILD)/ide/loader.sym)

$(IDE_DSK): $(BUILD)/ide/loader.bin $(RUNTIME) $(IDE) $(COMPILER) $(wildcard examples/*.sb) \
		tests/programs/incbin.sb tests/programs/SHAPE.BIN tools/dsk_ext.py tools/sbtext.py
	@rm -rf $(IDE_DISC) $@ && mkdir -p $(IDE_DISC)
	@cp $(BUILD)/ide/loader.bin $(IDE_DISC)/SB.BIN
	@cp $(RUNTIME) $(IDE_DISC)/SBRT.BIN
	@cp $(IDE) $(IDE_DISC)/SBED.BIN
	@cp $(COMPILER) $(IDE_DISC)/SBCP.BIN
	@$(PYTHON) tools/sbtext.py examples/starcatch.sb $(IDE_DISC)/STARCAT.SB
	@$(PYTHON) tools/sbtext.py examples/m1demo.sb $(IDE_DISC)/M1DEMO.SB
	@$(PYTHON) tools/sbtext.py examples/procs.sb $(IDE_DISC)/PROCS.SB
	@$(PYTHON) tools/sbtext.py examples/sound.sb $(IDE_DISC)/SOUND.SB
	@$(PYTHON) tools/sbtext.py examples/scroll.sb $(IDE_DISC)/SCROLL.SB
	@$(PYTHON) tools/sbtext.py examples/glimmer.sb $(IDE_DISC)/GLIMMER.SB
	@$(PYTHON) tools/sbtext.py examples/stype.sb $(IDE_DISC)/STYPE.SB
	@$(PYTHON) tools/sbtext.py examples/first.sb $(IDE_DISC)/FIRST.SB
	@$(PYTHON) tools/sbtext.py examples/drift.sb $(IDE_DISC)/DRIFT.SB
	@$(PYTHON) tools/sbtext.py tests/programs/incbin.sb $(IDE_DISC)/INCBIN.SB
	@cp tests/programs/SHAPE.BIN $(IDE_DISC)/SHAPE.BIN
	$(IDSK) $@ -n > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/SB.BIN -t 1 -c 8000 -e 8000 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/SBRT.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/SBED.BIN -t 1 -c 4000 -e 4000 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/SBCP.BIN -t 1 -c 4000 -e 4000 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/STARCAT.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/M1DEMO.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/PROCS.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/SOUND.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/SCROLL.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/GLIMMER.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/STYPE.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/FIRST.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/DRIFT.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/INCBIN.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(IDE_DISC)/SHAPE.BIN -t 1 -c 4000 -e 4000 > /dev/null 2>&1
	$(PYTHON) -I tools/dsk_ext.py --fit $@

ide: $(IDE_DSK)

run-ide: $(IDE_DSK)
	$(CAP32) -a 'run"sb\n' $(abspath $(IDE_DSK))

# KEYS: keys given to the editor as if typed (tools/idekeys.py has the
# words), before the screenshot. SBT.BIN is the loader with them in it.
KEYS ?= F3 "starcat.sb" RETURN
shot-ide: $(IDE_DSK) FORCE
	@mkdir -p $(BUILD)/ide/keys
	$(PYTHON) tools/idekeys.py '$(KEYS) HOLD' > $(BUILD)/ide/keys/keys.inc
	$(call asm,src/ide/loader.asm,$(BUILD)/ide/SBT.BIN,$(BUILD)/ide/sbt.sym,-I $(BUILD)/ide/keys -DKEY_SCRIPT=1)
	@cp $(IDE_DSK) $(BUILD)/sbide_keys.dsk
	@$(IDSK) $(BUILD)/sbide_keys.dsk -i $(BUILD)/ide/SBT.BIN -t 1 -c 8000 -e 8000 > /dev/null 2>&1
	@$(PYTHON) -I tools/dsk_ext.py --fit $(BUILD)/sbide_keys.dsk
	$(call shot,$(BUILD)/sbide_keys.dsk,run\"sbt,ide,$(SHOT_KEYS))

# --- the disc that is given out ---------------------------------------------
#
# build/superbasic.dsk: the editor's disc, and on it the three games as
# RUN"STARCAT, RUN"GLIMMER and RUN"STYPE start them, and the benchmark both ways:
# BENCH.SB for the editor, BENCH.BAS for Locomotive BASIC (RUN"BENCH).
# It fits a real disc of 40 tracks (--fit), with room left to work on.

RELEASE      := $(BUILD)/superbasic.dsk
RELEASE_DISC := $(BUILD)/release

$(RELEASE): $(IDE_DSK) examples/starcatch.sb examples/glimmer.sb examples/stype.sb bench/bench.sb bench/bench.bas \
		$(RUNTIME) $(SBC_SRC) tools/dsk_ext.py tools/sbtext.py
	@rm -rf $(RELEASE_DISC) $@ && mkdir -p $(RELEASE_DISC)
	$(SBC) examples/starcatch.sb -o $(RELEASE_DISC)/STARCAT.BIN
	$(SBC) examples/glimmer.sb -o $(RELEASE_DISC)/GLIMMER.BIN
	$(SBC) examples/stype.sb -o $(RELEASE_DISC)/STYPE.BIN
	@$(PYTHON) tools/sbtext.py bench/bench.sb $(RELEASE_DISC)/BENCH.SB
	@sed 's/$$/\r/' bench/bench.bas > $(RELEASE_DISC)/BENCH.BAS
	@cp $(IDE_DSK) $@
	$(IDSK) $@ -i $(RELEASE_DISC)/STARCAT.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(RELEASE_DISC)/GLIMMER.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(RELEASE_DISC)/STYPE.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(RELEASE_DISC)/BENCH.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(RELEASE_DISC)/BENCH.BAS -t 0 > /dev/null 2>&1
	$(PYTHON) -I tools/dsk_ext.py --fit $@

release: $(RELEASE)

run-release: $(RELEASE)
	$(CAP32) -a 'cat\n' $(abspath $(RELEASE))

# build/sbtrack.dsk, the second disc: the tracker, written in SuperBasic
# (tracker/tracker.sb, docs/TRACKER.md). RUN"TRACKER starts it. DEMO.MUS is
# a tune as it saves them, PLAYMUS a program that plays one (RUN"PLAYMUS),
# and the two texts are there for the editor. The rest of the disc is for
# tunes: 59 more files, as a disc's directory holds 64.

TRACKER      := $(BUILD)/sbtrack.dsk
TRACKER_DISC := $(BUILD)/tracker/disc

$(TRACKER): tracker/tracker.sb tracker/playmus.sb tracker/demo.txt tools/sbmus.py \
		$(RUNTIME) $(SBC_SRC) tools/dsk_ext.py tools/sbtext.py
	@rm -rf $(TRACKER_DISC) $@ && mkdir -p $(TRACKER_DISC)
	$(SBC) tracker/tracker.sb -o $(TRACKER_DISC)/TRACKER.BIN
	$(SBC) tracker/playmus.sb -o $(TRACKER_DISC)/PLAYMUS.BIN
	$(PYTHON) tools/sbmus.py tracker/demo.txt $(TRACKER_DISC)/DEMO.MUS
	@$(PYTHON) tools/sbtext.py tracker/tracker.sb $(TRACKER_DISC)/TRACKER.SB
	@$(PYTHON) tools/sbtext.py tracker/playmus.sb $(TRACKER_DISC)/PLAYMUS.SB
	$(IDSK) $@ -n > /dev/null 2>&1
	$(IDSK) $@ -i $(TRACKER_DISC)/TRACKER.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(TRACKER_DISC)/PLAYMUS.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(TRACKER_DISC)/DEMO.MUS -t 1 -c 4000 -e 4000 > /dev/null 2>&1
	$(IDSK) $@ -i $(TRACKER_DISC)/TRACKER.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(TRACKER_DISC)/PLAYMUS.SB -t 1 > /dev/null 2>&1
	$(PYTHON) -I tools/dsk_ext.py --fit $@

tracker: $(TRACKER)

run-tracker: $(TRACKER)
	$(CAP32) -a 'run"tracker\n' $(abspath $(TRACKER))

# build/sbsprite.dsk, the third disc: the sprite and map editor, written in
# SuperBasic (sprites/sprites.sb, docs/SPRITES.md). RUN"SPRITES starts it.
# DEMO is six pictures as it saves them, as sprites and as tiles, and a
# map of the tiles; SHOW a program that draws the map and walks a sprite
# over it (RUN"SHOW). The two texts are there for the editor.

SPRITES      := $(BUILD)/sbsprite.dsk
SPRITES_DISC := $(BUILD)/sprites/disc

$(SPRITES): sprites/sprites.sb sprites/show.sb sprites/demo.txt sprites/demomap.txt tools/sbspr.py \
		$(RUNTIME) $(SBC_SRC) tools/dsk_ext.py tools/sbtext.py
	@rm -rf $(SPRITES_DISC) $@ && mkdir -p $(SPRITES_DISC)
	$(SBC) sprites/sprites.sb -o $(SPRITES_DISC)/SPRITES.BIN
	$(SBC) sprites/show.sb -o $(SPRITES_DISC)/SHOW.BIN
	$(PYTHON) tools/sbspr.py sprites/demo.txt $(SPRITES_DISC)/DEMO.SPR
	$(PYTHON) tools/sbspr.py sprites/demo.txt $(SPRITES_DISC)/DEMO.TIL
	$(PYTHON) tools/sbspr.py sprites/demomap.txt $(SPRITES_DISC)/DEMO.MAP
	@$(PYTHON) tools/sbtext.py sprites/sprites.sb $(SPRITES_DISC)/SPRITES.SB
	@$(PYTHON) tools/sbtext.py sprites/show.sb $(SPRITES_DISC)/SHOW.SB
	$(IDSK) $@ -n > /dev/null 2>&1
	$(IDSK) $@ -i $(SPRITES_DISC)/SPRITES.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(SPRITES_DISC)/SHOW.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(SPRITES_DISC)/DEMO.SPR -t 1 -c 4000 -e 4000 > /dev/null 2>&1
	$(IDSK) $@ -i $(SPRITES_DISC)/DEMO.TIL -t 1 -c 4000 -e 4000 > /dev/null 2>&1
	$(IDSK) $@ -i $(SPRITES_DISC)/DEMO.MAP -t 1 -c 4000 -e 4000 > /dev/null 2>&1
	$(IDSK) $@ -i $(SPRITES_DISC)/SPRITES.SB -t 1 > /dev/null 2>&1
	$(IDSK) $@ -i $(SPRITES_DISC)/SHOW.SB -t 1 > /dev/null 2>&1
	$(PYTHON) -I tools/dsk_ext.py --fit $@

sprites: $(SPRITES)

run-sprites: $(SPRITES)
	$(CAP32) -a 'run"sprites\n' $(abspath $(SPRITES))

# The tune as Caprice32 plays it, for ears, and its notes measured against
# the text it was made of (tools/sbhear.py). Half a minute, at a CPC's speed.
hear: $(TRACKER)
	$(PYTHON) tools/sbhear.py $(TRACKER) --tune tracker/demo.txt --wav $(BUILD)/demo_tune.wav

# The three routines of the tracker that reach the disc: tracker.sb has
# their bytes, and a test holds the two to each other.
$(BUILD)/tracker/disc.bin: tracker/disc.asm src/firmware.inc
	$(call asm,tracker/disc.asm,$@,$(BUILD)/tracker/disc.sym)

# What the editor does when the disc says no (docs/MANUAL.md, section 10).
trouble: $(IDE_DSK)
	$(PYTHON) tools/trouble.py

# --- tests in a Z80 emulator ------------------------------------------------

test: $(RUNTIME) $(IDE) $(COMPILER) $(RELEASE) $(TRACKER) $(SPRITES) $(BUILD)/tracker/disc.bin
	$(PYTHON) -m unittest discover -s tests

# The same, with every program that a test runs started from the file f9
# would write of it: the parts of the runtime that file has not got are
# HALTs, so a program that needed one of them stops, and its test fails.
test-packed: $(RUNTIME) $(IDE) $(COMPILER) $(RELEASE) $(TRACKER) $(SPRITES) $(BUILD)/tracker/disc.bin
	SB_PACKED=1 $(PYTHON) -m unittest discover -s tests

costs: $(RUNTIME)
	$(PYTHON) tools/costs.py

tokens:
	$(PYTHON) tools/sbtokens.py --doc

# --- memory experiments -----------------------------------------------------

PROBE_SRC := src/probe/probe.asm src/probe/bank.asm src/firmware.inc

# $(call probe_dsk,disc,value of PROBE_TOP)
define probe_dsk
	$(call asm,src/probe/probe.asm,$(BUILD)/probe/PROBE.BIN,$(BUILD)/probe/probe.sym,-DPROBE_TOP=$(2))
	$(call asm,src/probe/bank.asm,$(BUILD)/probe/PROBEBNK.BIN,$(BUILD)/probe/bank.sym)
	@printf 'SUPERBASIC\r\n' > $(BUILD)/probe/TEST.TXT
	@rm -f $(1)
	$(IDSK) $(1) -n > /dev/null 2>&1
	$(IDSK) $(1) -i $(BUILD)/probe/PROBE.BIN -t 1 -c 8000 -e 8000 > /dev/null 2>&1
	$(IDSK) $(1) -i $(BUILD)/probe/PROBEBNK.BIN -t 1 -c 4000 -e 4000 > /dev/null 2>&1
	$(IDSK) $(1) -i $(BUILD)/probe/TEST.TXT -t 0 > /dev/null 2>&1
	$(PYTHON) -I tools/dsk_ext.py --fit $(1)
endef

$(BUILD)/probe.dsk: $(PROBE_SRC) tools/dsk_ext.py
	$(call probe_dsk,$@,0xABFF)

$(BUILD)/probe_b0ff.dsk: $(PROBE_SRC) tools/dsk_ext.py
	$(call probe_dsk,$@,0xB0FF)

probe: $(BUILD)/probe.dsk $(BUILD)/probe_b0ff.dsk
	$(call shot,$(BUILD)/probe.dsk,print himem,himem,60)
	$(call shot,$(BUILD)/probe.dsk,run\"probe,probe-abff)
	$(call shot,$(BUILD)/probe_b0ff.dsk,run\"probe,probe-b0ff)

# --- benchmarks against Locomotive BASIC -------------------------------------

# How long Caprice32 is left running, in typed keys (about a frame each).
BENCH_SB_KEYS  ?= 1500
BENCH_BAS_KEYS ?= 30000

$(BUILD)/bench.dsk: bench/bench.sb bench/bench.bas $(RUNTIME) $(SBC_SRC) tools/dsk_ext.py
	@mkdir -p $(BUILD)/bench
	$(SBC) bench/bench.sb -o $(BUILD)/bench/SBENCH.BIN --listing $(BUILD)/bench/sbench.lst
	@sed 's/$$/\r/' bench/bench.bas > $(BUILD)/bench/BENCH.BAS
	@rm -f $@
	$(IDSK) $@ -n > /dev/null 2>&1
	$(IDSK) $@ -i $(BUILD)/bench/SBENCH.BIN -t 1 -c 0100 -e 0100 > /dev/null 2>&1
	$(IDSK) $@ -i $(BUILD)/bench/BENCH.BAS -t 0 > /dev/null 2>&1
	$(PYTHON) -I tools/dsk_ext.py --fit $@

bench: $(BUILD)/bench.dsk
	$(call shot,$(BUILD)/bench.dsk,run\"sbench,bench-sb,$(BENCH_SB_KEYS))
	$(call shot,$(BUILD)/bench.dsk,run\"bench,bench-bas,$(BENCH_BAS_KEYS))

clean:
	rm -rf $(BUILD)
