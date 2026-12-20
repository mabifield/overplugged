TARGET = rbcustoms
OBJS = main.o hook.o
INCDIR =
CFLAGS = -O2 -G0 -Wall -fno-pic -fno-builtin
CXXFLAGS = $(CFLAGS) -fno-exceptions -fno-rtti
ASFLAGS = $(CFLAGS)
BUILD_PRX = 1
PRX_EXPORTS = exports.exp
LIBDIR =
LDFLAGS = -nostartfiles
LIBS =
PSPSDK = $(shell psp-config --pspsdk-path)
include $(PSPSDK)/lib/build.mak
