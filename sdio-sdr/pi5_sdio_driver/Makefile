# make            module for the running kernel, and the reader
# make reader     the reader only (no kernel headers needed)
# make KDIR=...   module for another kernel tree
KDIR ?= /lib/modules/$(shell uname -r)/build
CFLAGS ?= -O2 -Wall -Wextra
all: module reader
module:
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules
reader: c6_sdio_read
c6_sdio_read: c6_sdio_read.c ../protocol/c6sdr_proto.h
	$(CC) $(CFLAGS) -std=gnu17 -I../protocol -o $@ c6_sdio_read.c
clean:
	rm -f c6_sdio_read c6_sdio_sdr.ko c6_sdio_sdr.o c6_sdio_sdr.mod c6_sdio_sdr.mod.c c6_sdio_sdr.mod.o Module.symvers modules.order .*.cmd .module-common.o
.PHONY: all module reader clean
