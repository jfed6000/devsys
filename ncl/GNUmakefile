# ncl/GNUmakefile - nitros9-c-libs' C library (their libc.a) built with
# devsys's tools, as lib/n9c.l (D106). The C library our F256 tools link
# with as they move to CMOC's convention (D104).
#
#   make -f GNUmakefile          # lib/n9c.l
#
# Their source is the clone harness/ncl.lock pins (ncl/fetch.sh puts it in
# NCLSRC, harness/ncl.py uses the same one), built as harness/ncl.py
# builds it: each .c through wcpp, wcc68 -m -s, wco68 -2 and was, each
# .as by was from their lib/ (their sources say "use ../include/os9.d").
# wlink reads a library once, top to bottom, so a member must come before
# the members it calls: the order is ncl/order, which harness/ncl.py
# works out and checks (ncl.py --write-order after moving the pin).

DEVSYS	:= $(abspath ..)
NCLSRC	?= $(DEVSYS)/corpus/nitros9-c-libs

WCPP	:= $(DEVSYS)/wcc/CPP/wcpp
WCC68	:= $(DEVSYS)/wcc/CC09/wcc68
WCO68	:= $(DEVSYS)/wcc/COpt/wco68
WAS	:= $(DEVSYS)/was/build/unix/was
HOSTTOOLS := $(WCPP) $(WCC68) $(WCO68) $(WAS)

OBJ	:= obj
LIB	:= lib
MEMBERS	:= $(shell cat order)
OBJS	:= $(MEMBERS:%=$(OBJ)/%.r)

# First the clone (each time: a quick check that it is at the pinned
# commit), then make again: a source that isn't there when make starts has
# no rule to build its member
all:
	sh fetch.sh $(NCLSRC)
	$(MAKE) -f GNUmakefile $(LIB)/n9c.l $(OBJ)/pfldummy.r

.PHONY: all clean
.DELETE_ON_ERROR:

$(LIB)/n9c.l: $(OBJS) order | $(LIB)
	cat $(OBJS) >$@

$(OBJ)/%.r: $(NCLSRC)/lib/%.c $(HOSTTOOLS) | $(OBJ)
	cd $(OBJ) && $(WCPP) -I=$(NCLSRC)/include $< >$*.i
	cd $(OBJ) && $(WCC68) -m -s $*.i -o=$*.raw.a
	cd $(OBJ) && $(WCO68) -2 <$*.raw.a >$*.a
	cd $(OBJ) && $(WAS) -o=$*.r $*.a >$*.lst || { cat $*.lst; exit 1; }

$(OBJ)/%.r: $(NCLSRC)/lib/%.as $(HOSTTOOLS) | $(OBJ)
	cd $(NCLSRC)/lib && $(WAS) -o=$(abspath $(OBJ))/$*.r $*.as >$(abspath $(OBJ))/$*.lst || { cat $(abspath $(OBJ))/$*.lst; exit 1; }

$(OBJ)/%.r: $(NCLSRC)/lib/%.asm $(HOSTTOOLS) | $(OBJ)
	cd $(NCLSRC)/lib && $(WAS) -o=$(abspath $(OBJ))/$*.r $*.asm >$(abspath $(OBJ))/$*.lst || { cat $(abspath $(OBJ))/$*.lst; exit 1; }

$(OBJ) $(LIB):
	mkdir -p $@

clean:
	rm -rf $(OBJ) $(LIB)
