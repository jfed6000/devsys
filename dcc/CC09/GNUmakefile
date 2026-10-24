-include local.make

DCCDIR	?= $(HOME)/.wcc
ARCH	?= -m32

CFLAGS	= -g $(ARCH) -fsigned-char -DFUNCNAME -DUNIX -DPTREE -DPROF -DREGCONTS \
	-Wall -Wno-incompatible-pointer-types -Wno-implicit-int \
	-Wno-implicit-function-declaration -Wno-parentheses \
	-Wno-return-type -Wno-char-subscripts -std=gnu89 \
	-DCKEYSFILE=\"$(DCCDIR)/ckeys\" -DMSGFILE=\"$(CURDIR)/wcc68.msg\"

LDFLAGS = $(ARCH) -g -lm

BINARY	= wcc68
CKEYS	= ckeys
# This is a nifty hack, 'wildcard' expands to files that exist...
DEPS	= cj.h msgs.h bank.h GNUmakefile $(wildcard local.make)
OBJS	= bool.o build.o cmain.o codgen.o declare.o floats.o get.o inits.o \
	lex.o local.o longs.o misc.o optim.o prtree.o regscont.o stats.o tb.o \
	tranexp.o fp6809.o symdb.o bank.o

$(BINARY):	$(OBJS) wcc68.msg
	$(CC) -o $@ $(OBJS) $(LDFLAGS) 


clean:
	rm -f $(BINARY) *.o

install: $(BINARY) $(CKEYS)
	install -D -t $(HOME)/bin $(BINARY)
	chmod 0600 ckeys
	install -D -t $(DCCDIR) ckeys

uninstall:
	-rm $(HOME)/bin/$(BINARY)
	-rm $(DCCDIR)/ckeys

$(OBJS) : $(DEPS)

.PHONY: clean install uninstall

# wcc68's message texts, one per line, from the comments in msgs.h (the
# native wcc68 reads them from /dd/SYS/wcc68.msg)
wcc68.msg: msgs.h
	sed -n 's|^#define M_[A-Z0-9_]* *"\\[0-7]*" /\* \(.*\) \*/$$|\1|p' $< >$@
