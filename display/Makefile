PREFIX ?= arm-none-eabi-
OUT = ../build
.PHONY: all FORCE
all: $(OUT)/panel.bin

$(OUT)/pixels.h: FORCE
	mkdir -p $(OUT)
	python3 convert.py "$(IMAGE)" > $@.tmp
	mv $@.tmp $@

$(OUT)/panel.elf: panel.c panel.ld $(OUT)/pixels.h
	$(PREFIX)gcc -mcpu=cortex-m4 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -I$(OUT) -Tpanel.ld -Wl,--build-id=none -o $@ panel.c
	$(PREFIX)size $@

$(OUT)/panel.bin: $(OUT)/panel.elf
	$(PREFIX)objcopy -O binary $< $@
	python3 verify.py $@
