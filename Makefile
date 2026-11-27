# SuperBasic CPC build
#   make          assemble build/sb.dsk
#   make run      boot it in Caprice32 (RUN"SB")
#   make shot     boot it headless and save a screenshot in build/shots
#   make test     the runtime routines in a Z80 emulator; the documents
#                 that are checked against the code
#   make costs    T-states of the runtime routines
#   make tokens   write the keyword table of docs/TOKENS.md from src/tokens.def
#   make probe    the memory experiments of docs/MEMORY.md: build/probe.dsk
#                 run headless three ways, one screenshot each
#   make bench    bench/bench.sb and bench/bench.bas run in Caprice32, a
#                 screenshot of each with its times (docs/BENCHMARKS.md)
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

.PHONY: all run shot test costs tokens probe bench clean
all: $(DSK)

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

# The compiler: SOURCE.sb -> the runtime at #0100 and the program at #2000.
SBC     := $(PYTHON) tools/sbc.py
SBC_SRC := tools/sbc.py tools/sbcompiler.py tools/sbtokens.py src/tokens.def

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

# --- tests in a Z80 emulator ------------------------------------------------

test: $(RUNTIME)
	$(PYTHON) -m unittest discover -s tests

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
