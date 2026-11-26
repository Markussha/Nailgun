/* SCOoOTER default layout (simple/medium/high _nopred testConfigs):
 * IMEM: 0x00000000 + 64K
 * DMEM: 0x00010000 + 64K
 * CTRL: 0x00020000 (write-only region; cocotb TB intercepts).
 */
ENTRY(_start)
MEMORY
{
    imem (rxa) : ORIGIN = 0x00000000, LENGTH = 64K
    dmem (rwa) : ORIGIN = 0x00010000, LENGTH = 64K
    ctrl (w)   : ORIGIN = 0x00020000, LENGTH = 4K
}
SECTIONS
{
    __stack_size = 0x1000;
    __indata_size = 0x1000;
    __resdata_offset = 0xE000;
    __ctx_size = 0x1000;

    . = ORIGIN(imem);

    .text.init : {
            * (.text.init);
    } > imem
    .text.irq : ALIGN(0x100) {
          * (.text.freertos_risc_v_trap_handler);
          * (.text.trap_handler)
    } > imem
    .text : {
          * (.text);
    } > imem
    .interp : { *(.interp) } > imem
    .eh_frame : {
        *(.eh_frame)
    } > imem

    . = ORIGIN(dmem);
    PROVIDE( _test_indata = ORIGIN(dmem) );
    .rodata : {
          * (.srodata*);
          * (.rodata*);
    } > dmem
    .sdata : {
          * (.sdata*);
    } > dmem
    .sbss : {
         * (.sbss*);
    } > dmem
    .data : {
        * (.data*);
    } > dmem
    .bss : {
         * (.bss*);
    } > dmem
    PROVIDE ( _heap_start = .);

    .ctx_states ORIGIN(dmem) + LENGTH(dmem) - __stack_size - __ctx_size:
    {
        PROVIDE (_ctx_state_start = .);
        PROVIDE (_ctx_state_end = . + __ctx_size);
    } > dmem

    .stack ORIGIN(dmem) + LENGTH(dmem) - __stack_size:
    {
        PROVIDE( _sp = .  + __stack_size);
        PROVIDE (_stack_top = . + __stack_size);
    } > dmem

    _ctrlmem      = ORIGIN(ctrl);
    _test_resdata = ORIGIN(ctrl) + __resdata_offset;
}
