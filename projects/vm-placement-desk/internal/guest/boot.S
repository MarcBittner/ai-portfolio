# 512-byte boot sector: the whole guest "workload".
# Writes one byte in each of PAGES 4 KiB pages from 1 MiB up, then adds 1 to the
# counter at 0x8000, spins DELAY times, and repeats. PAGES and DELAY are patched in.
.code16
.globl _start
_start:
    cli
    xorw %ax, %ax
    movw %ax, %ds
    inb $0x92, %al
    orb $2, %al
    outb %al, $0x92
    lgdtl 0x7c00 + gdtdesc - _start
    movl %cr0, %eax
    orb $1, %al
    movl %eax, %cr0
    ljmpl $8, $(0x7c00 + pm - _start)
.code32
pm:
    movw $16, %ax
    movw %ax, %ds
    movl $0, 0x8000
sweep:
    movl $0x100000, %esi
    movl 0x7c00 + pages - _start, %ecx
page:
    incb (%esi)
    addl $4096, %esi
    decl %ecx
    jnz page
    incl 0x8000
    movl 0x7c00 + delay - _start, %ecx
    jecxz sweep
spin:
    decl %ecx
    jnz spin
    jmp sweep
.align 8
gdt:
    .quad 0
    .quad 0x00cf9a000000ffff
    .quad 0x00cf92000000ffff
gdtdesc:
    .word . - gdt - 1
    .long 0x7c00 + gdt - _start
.org 496
pages:
    .long 1
delay:
    .long 0
.org 510
    .word 0xaa55
