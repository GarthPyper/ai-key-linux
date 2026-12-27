ENTRY(reset)
MEMORY {
    FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 1024K
    SRAM (rw) : ORIGIN = 0x20000000, LENGTH = 64K
}
SECTIONS {
    .vectors : { KEEP(*(.vectors)) } > FLASH
    .text : { *(.text*) *(.rodata*) } > FLASH
    .data : { *(.data*) *(.bss*) *(COMMON) } > SRAM
    ASSERT(SIZEOF(.data) == 0, "Startup assumes no writable globals")
}
