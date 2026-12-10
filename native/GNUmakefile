# native/GNUmakefile - cross-build the devsys tools for the 6809 (phase 7)
#
# Builds was, wlink and DCC (wcc, wcpp, wcc68p1/p2, wco68) as OS-9 Level 2
# modules, compiled on Linux by devsys's own DCC and linked by its own wlink
# against devsys's C library (clib/, step 18). The result is what goes onto the F256:
#
#   make -f GNUmakefile          # everything into bin/
#   make -f GNUmakefile was      # one tool
#
# Each .c goes through the same passes the wcc driver runs on the F256:
#   wcpp (preprocess) -> wcc68 (compile) -> wco68 (optimise) -> was (assemble)
# and the .r files are linked with cstart.r, sys.l and clib.l.
# The host tools must be built first (see CLAUDE.md "Key files").

DEVSYS	:= $(abspath ..)
CLIB	:= $(DEVSYS)/clib/lib
CLIBS	:= $(CLIB)/cstart.r $(CLIB)/sys.l $(CLIB)/clib.l

DCPP	:= $(DEVSYS)/wcc/CPP/wcpp
DCC68	:= $(DEVSYS)/wcc/CC09/wcc68
DCO68	:= $(DEVSYS)/wcc/COpt/wco68
LAS	:= $(DEVSYS)/was/build/unix/was
LLINK	:= $(DEVSYS)/wlink/wlink
# Our tools and the wcc library are K&R C, built as before step 34 (D82):
# wcpp without __STDC__ (so the headers' K&R declarations; not wcpp -k,
# which also drops __DCC__ and changes macro expansion), wcc68 -k (void
# is an int)
KRCPP	:= -U__STDC__
KR	:= -k

HOSTTOOLS := $(DCPP) $(DCC68) $(DCO68) $(LAS) $(LLINK)

# Retiring the wcc library (D104, D107): a tool with TOOL_CONV := cmoc is
# built in CMOC's convention (wcc68 -m, as wcc -C) with nitros9-c-libs'
# headers and linked with their C library (ncl/, D106) and our CMOC
# runtime (wcc/rt, D115: wcstart.r, wcrt.l), in wcc -C's library order;
# the others as before, Microware's, with the wcc library
NCLSRC	:= $(DEVSYS)/corpus/nitros9-c-libs
NCL	:= $(DEVSYS)/ncl/lib/n9c.l
RTLIB	:= $(DEVSYS)/wcc/rt/lib
CMOCRT	:= $(RTLIB)/wcstart.r $(RTLIB)/wcrt.l

# -2: the optimizer's Level 2 patterns (D4). Level 2 data starts at
# address 0, so Y is always 0 and "leax >n,y" can be "ldx #n".
OPTFLAGS := -2

OBJ	:= obj
BIN	:= bin

# Per tool: source directory, objects, preprocessor defines, and extra
# memory (wlink -M, in 256-byte pages) added to the module's data size.
# The values are those of the tools' original native makefiles, except
# wcc68 (10, not 8). wcpp also takes its tables from this space (ibrk);
# with 16 pages it stops early without an error. wcpp itself defines OS9
# and _OS9, as the native cc does. See docs/DESIGN.md D20 and D25.
was_DIR		:= $(DEVSYS)/was
was_OBJS	:= rma_main globals findcmd part3 registers directives labels numeric \
		   file_io macros symtab bank module lwobj preload sizing defsimg \
		   lwstruct
was_DEFS	:= -DCOCO
# 8 pages: the stack, stdio buffers and getmem's ibrk memory share this
# space (D30). The data area must stay in one 8K block with the
# parameters (up to 200 bytes), so that a 6-block was still forks (D37)
was_MEM		:= 8
was_CONV	:= cmoc
# No stack checks (-s) in these: they don't recurse, and every call into
# them comes from a checked function. The symbol accessors are was's
# hottest calls, and the 6-byte check per function is room was needs: the
# module must stay at most 48,384 bytes (6 blocks ending by $FD00, D37).
# labels, sizing and macros joined for lwasm's export/extern (D76): none
# asks more than 32 bytes beyond the check's 64-byte margin
was_NOCHECK	:= symtab bank defsimg module preload findcmd labels sizing macros registers

wlink_DIR	:= $(DEVSYS)/wlink
wlink_OBJS	:= rlink_main globals rl_02 rl_03 misc rl_05 util lwsel bigbuf
wlink_DEFS	:= -DCOCO
wlink_MEM	:= 10
wlink_CONV	:= cmoc

wcpp_DIR	:= $(DEVSYS)/wcc/CPP
wcpp_OBJS	:= main misc scan dues eval history lex macros parse
wcpp_DEFS	:= -DDCC
wcpp_MEM	:= 135
wcpp_CONV	:= cmoc

# wcc68 as two passes (step 34, D74): pass 1 reads the C and writes the
# intermediate file, pass 2 writes the assembly; the one-pass wcc68 (48,076
# bytes, 308 under its limit, D25) is now Linux's only. Its flags: no
# -DPROF (no "wcc -p" natively), -s (no stack checks, as natively); each
# pass starts small (F$Fork won't fill all 8 slots) and grows with sbrk
wcc68p1_DIR	:= $(DEVSYS)/wcc/CC09
wcc68p1_OBJS	:= cmain misc build optim stats inits get local lex declare \
		   fp6809 symdb bank ir1
wcc68p1_DEFS	:= -DREGCONTS -DWPASS1
wcc68p1_MEM	:= 10
wcc68p1_CC	:= -s
wcc68p1_CONV	:= cmoc
wcc68p2_DIR	:= $(DEVSYS)/wcc/CC09
wcc68p2_OBJS	:= ir2 misc longs floats codgen local tranexp regscont bool \
		   symdb bank
wcc68p2_DEFS	:= -DREGCONTS -DWPASS2
wcc68p2_MEM	:= 10
wcc68p2_CC	:= -s
wcc68p2_CONV	:= cmoc

wco68_DIR	:= $(DEVSYS)/wcc/COpt
wco68_OBJS	:= main parse labels inst optim match misc ctype bank
wco68_DEFS	:=
# no stack checks in the bank accessor (called for every record access)
wco68_NOCHECK	:= bank
wco68_MEM	:= 10
wco68_CONV	:= cmoc

wcc_DIR		:= $(DEVSYS)/wcc/driver
wcc_OBJS	:= wcc
wcc_DEFS	:=
wcc_CONV	:= cmoc

# make: CoCoC's make (Tim Koonce's), forked into devsys (step 15, D45).
# wcpp defines OS9 itself; -s as its original OS-9 makefile had
make_DIR	:= $(DEVSYS)/make
make_OBJS	:= check input macro main make reader rules files
make_DEFS	:=
make_CC		:= -s
# 4 pages more (D110): built without stack checks (-s, as its original
# makefile), so nothing stops the stack running into the stdio buffers
# ibrk takes below it; their exit flush made stdout buffered, one more
# buffer, and the stack ran into it
make_MEM	:= 4
make_CONV	:= cmoc

TOOLS	:= was wlink wcpp wcc68p1 wcc68p2 wco68 wcc make
# The tools that map RAM blocks into windows (F$MapBlk): topslot.py
# reports their room and whether slot 7 is free (D69). TOPSLOT= skips
# it, for a build with no Python (make check, step 33)
MAPPERS	:= was wlink wcc68p1 wcc68p2 wco68
TOPSLOT	?= python3 $(DEVSYS)/harness/topslot.py

# The wcc library too, which no tool links any more (phase C) but the
# harness's Microware-convention tests still do, until phase D (D104)
all: $(TOOLS) $(CLIBS)

.PHONY: all clean $(TOOLS)

# $(1) = tool name
define TOOL
$(1): $(BIN)/$(1)

# A stamp named after the tool's convention: changing TOOL_CONV makes a
# new one, newer than every object, so they are all compiled again (D108)
$(OBJ)/$(1)/.conv-$(if $(CMOC_$(1)),cmoc,mw): | $(OBJ)/$(1)
	rm -f $(OBJ)/$(1)/.conv-*
	touch $$@

$(OBJ)/$(1)/%.r: $$($(1)_DIR)/%.c $$(wildcard $$($(1)_DIR)/*.h) $(HOSTTOOLS) $(if $(CMOC_$(1)),$(NCL)) $(OBJ)/$(1)/.conv-$(if $(CMOC_$(1)),cmoc,mw) | $(OBJ)/$(1)
	cd $(OBJ)/$(1) && $(DCPP) $(KRCPP) $$($(1)_DEFS) -I=$$($(1)_DIR) -I=$(if $(CMOC_$(1)),$(NCLSRC)/include,$(DEVSYS)/clib/include) $$< >$$*.i
	cd $(OBJ)/$(1) && $(DCC68) $(KR) $(if $(CMOC_$(1)),-m) $$($(1)_CC) $$(if $$(filter $$*,$$($(1)_NOCHECK)),-s) $$*.i -o=$$*.raw.a
	cd $(OBJ)/$(1) && $(DCO68) $(OPTFLAGS) <$$*.raw.a >$$*.a
	cd $(OBJ)/$(1) && $(LAS) -l -s -o=$$*.r $$*.a >$$*.lst || { grep -B1 -A1 '\*\*\*' $$*.lst; exit 1; }

$(BIN)/$(1): $$(patsubst %,$(OBJ)/$(1)/%.r,$$($(1)_OBJS)) $(if $(CMOC_$(1)),$(CMOCRT) $(NCL),$(CLIBS)) | $(BIN)
	$(LLINK) -o=$$@ -n=$(1) $(if $($(1)_MEM),-M=$($(1)_MEM)) -m -s $(if $(CMOC_$(1)),$(RTLIB)/wcstart.r,$(CLIB)/cstart.r) $$(patsubst %,$(OBJ)/$(1)/%.r,$$($(1)_OBJS)) $(if $(CMOC_$(1)),-l=$(NCL) -l=$(NCL) -l=$(RTLIB)/wcrt.l -l=$(NCL),-l=$(CLIB)/sys.l -l=$(CLIB)/clib.l) >$(OBJ)/$(1).map
	$(if $(and $(TOPSLOT),$(filter $(1),$(MAPPERS))),$(TOPSLOT) $$@:$(OBJ)/$(1).map || { rm -f $$@; exit 1; })

$(OBJ)/$(1):
	mkdir -p $$@
endef

$(foreach t,$(TOOLS),$(eval CMOC_$(t) := $(filter cmoc,$($(t)_CONV))))
$(foreach t,$(TOOLS),$(eval $(call TOOL,$(t))))

$(BIN):
	mkdir -p $@

# The libraries: clib's own makefile, when a tool or a library source
# changed. A stamp, not a grouped target (&:, GNU make 4.3): macOS and
# GnuWin32 have make 3.81 (step 33)
$(CLIBS): $(CLIB)/.stamp
$(CLIB)/.stamp: $(HOSTTOOLS) $(shell find $(DEVSYS)/clib/klibc $(DEVSYS)/clib/syslib $(DEVSYS)/wcc/rt/defs $(DEVSYS)/clib/include -type f) $(DEVSYS)/clib/GNUmakefile
	$(MAKE) -C $(DEVSYS)/clib -f GNUmakefile
	touch $@

# wcc's runtime for CMOC's convention (D115): its own makefile
$(CMOCRT): $(RTLIB)/.stamp
$(RTLIB)/.stamp: $(HOSTTOOLS) $(shell find $(DEVSYS)/wcc/rt -maxdepth 2 -type f -name '*.[ac]') $(DEVSYS)/wcc/rt/GNUmakefile
	$(MAKE) -C $(DEVSYS)/wcc/rt -f GNUmakefile
	touch $@

# nitros9-c-libs' library (D106): its own makefile, which first checks
# the clone is at the pinned commit
$(NCL): $(HOSTTOOLS) $(DEVSYS)/ncl/order $(DEVSYS)/ncl/GNUmakefile
	$(MAKE) -C $(DEVSYS)/ncl -f GNUmakefile

# The object list of one tool, in link order, and its extra memory
# (harness/native.py)
print-%:
	@echo $($*_OBJS)

printmem-%:
	@echo $($*_MEM)

clean:
	rm -rf $(OBJ) $(BIN)
