/* UNCRUSTIFY-OFF */
#ifndef BSP_LINKER_H
 #define BSP_LINKER_H

/***********************************************************************************************************************
 * Macro definitions
 **********************************************************************************************************************/

/******* Solution Definitions *************/
#define BSP_PARTITION_RAM_CPU0_S_START (0x20000000)
#define BSP_PARTITION_RAM_CPU0_S_SIZE (0x3FC00)
#define BSP_PARTITION_RAM_CPU0_C_START (0x2003FC00)
#define BSP_PARTITION_RAM_CPU0_C_SIZE (0x400)
#define BSP_PARTITION_RAM_CPU0_N_START (0x20040000)
#define BSP_PARTITION_RAM_CPU0_N_SIZE (0x40000)
#define BSP_PARTITION_RAM_BL_CPU0_S_START (0x20000000)
#define BSP_PARTITION_RAM_BL_CPU0_S_SIZE (0x3800)
#define BSP_PARTITION_FLASH_BL_CPU0_S_START (0x00000000)
#define BSP_PARTITION_FLASH_BL_CPU0_S_SIZE (0x18000)
#define BSP_PARTITION_UNUSED_SCRATCH_START (0x00018000)
#define BSP_PARTITION_UNUSED_SCRATCH_SIZE (0x8000)
#define BSP_PARTITION___BL_0_S_H_START (0x00020000)
#define BSP_PARTITION___BL_0_S_H_SIZE (0x200)
#define BSP_PARTITION___BL_0_S_I_START (0x00020200)
#define BSP_PARTITION___BL_0_S_I_SIZE (0x7FE00)
#define BSP_PARTITION___BL_0_S_T_START (0x000A0000)
#define BSP_PARTITION___BL_0_S_T_SIZE (0x0)
#define BSP_PARTITION___BL_0_P_H_START (0x000A0000)
#define BSP_PARTITION___BL_0_P_H_SIZE (0x200)
#define BSP_PARTITION_FLASH_CPU0_S_START (0x000A0200)
#define BSP_PARTITION_FLASH_CPU0_S_SIZE (0x7F600)
#define BSP_PARTITION_FLASH_CPU0_C_START (0x0011F800)
#define BSP_PARTITION_FLASH_CPU0_C_SIZE (0x800)
#define BSP_PARTITION___BL_0_P_T_START (0x00120000)
#define BSP_PARTITION___BL_0_P_T_SIZE (0x0)
#define BSP_PARTITION___BL_1_P_H_START (0x00120000)
#define BSP_PARTITION___BL_1_P_H_SIZE (0x200)
#define BSP_PARTITION_FLASH_CPU0_N_START (0x00120200)
#define BSP_PARTITION_FLASH_CPU0_N_SIZE (0x6FE00)
#define BSP_PARTITION___BL_1_P_T_START (0x00190000)
#define BSP_PARTITION___BL_1_P_T_SIZE (0x0)
#define BSP_PARTITION___BL_1_S_H_START (0x00190000)
#define BSP_PARTITION___BL_1_S_H_SIZE (0x200)
#define BSP_PARTITION___BL_1_S_I_START (0x00190200)
#define BSP_PARTITION___BL_1_S_I_SIZE (0x6FE00)
#define BSP_PARTITION___BL_1_S_T_START (0x00200000)
#define BSP_PARTITION___BL_1_S_T_SIZE (0x0)
#define BSP_PARTITION_DATA_FLASH_CPU0_S_START (0x08000000)
#define BSP_PARTITION_DATA_FLASH_CPU0_S_SIZE (0x2000)
#define BSP_PARTITION_DATA_FLASH_CPU0_N_START (0x08002000)
#define BSP_PARTITION_DATA_FLASH_CPU0_N_SIZE (0x0)
#define BSP_PARTITION_DATA_FLASH_BL_CPU0_S_START (0x08000000)
#define BSP_PARTITION_DATA_FLASH_BL_CPU0_S_SIZE (0x0)
#define BSP_PARTITION_QSPI_FLASH_CPU0_S_START (0x60000000)
#define BSP_PARTITION_QSPI_FLASH_CPU0_S_SIZE (0x2000000)
#define BSP_PARTITION_QSPI_FLASH_CPU0_N_START (0x62000000)
#define BSP_PARTITION_QSPI_FLASH_CPU0_N_SIZE (0x2000000)
#define BSP_PARTITION_QSPI_FLASH_BL_CPU0_S_START (0x60000000)
#define BSP_PARTITION_QSPI_FLASH_BL_CPU0_S_SIZE (0x0)
#define BSP_PARTITION_OSPI0_CS0_CPU0_S_START (0x68000000)
#define BSP_PARTITION_OSPI0_CS0_CPU0_S_SIZE (0x4000000)
#define BSP_PARTITION_OSPI0_CS0_CPU0_N_START (0x6C000000)
#define BSP_PARTITION_OSPI0_CS0_CPU0_N_SIZE (0x4000000)
#define BSP_PARTITION_OSPI0_CS0_BL_CPU0_S_START (0x68000000)
#define BSP_PARTITION_OSPI0_CS0_BL_CPU0_S_SIZE (0x0)
#define BSP_PARTITION_OSPI0_CS1_CPU0_S_START (0x70000000)
#define BSP_PARTITION_OSPI0_CS1_CPU0_S_SIZE (0x8000000)
#define BSP_PARTITION_OSPI0_CS1_CPU0_N_START (0x78000000)
#define BSP_PARTITION_OSPI0_CS1_CPU0_N_SIZE (0x8000000)
#define BSP_PARTITION_OSPI0_CS1_BL_CPU0_S_START (0x70000000)
#define BSP_PARTITION_OSPI0_CS1_BL_CPU0_S_SIZE (0x0)

/***********************************************************************************************************************
 * Typedef definitions
 **********************************************************************************************************************/
/* linker generated initialization table data structures types */
typedef enum e_bsp_init_mem
{
    INIT_MEM_ZERO,
    INIT_MEM_FLASH,
    INIT_MEM_DATA_FLASH,
    INIT_MEM_RAM,
    INIT_MEM_DTCM,
    INIT_MEM_ITCM,
    INIT_MEM_CTCM,
    INIT_MEM_STCM,
    INIT_MEM_OSPI0_CS0,
    INIT_MEM_OSPI0_CS1,
    INIT_MEM_OSPI1_CS0,
    INIT_MEM_OSPI1_CS1,
    INIT_MEM_QSPI_FLASH,
    INIT_MEM_SDRAM,
    INIT_MEM_SIP_FLASH,
} bsp_init_mem_t;

typedef struct st_bsp_init_type
{
    uint32_t copy_64              : 8; /* if 1, must use 64 bit copy operation (to keep ecc happy) */
    uint32_t external             : 8; /* =1 if either source or destination is external, else 0  */
    uint32_t source_type          : 8;
    uint32_t destination_type     : 8;
} bsp_init_type_t;

typedef struct st_bsp_init_zero_info
{
    uint32_t * const p_base;
    uint32_t * const p_limit;
    bsp_init_type_t  type;
} bsp_init_zero_info_t;

typedef struct st_bsp_init_copy_info
{
    uint32_t * const p_base;
    uint32_t * const p_limit;
    uint32_t * const p_load;
    bsp_init_type_t  type;
} bsp_init_copy_info_t;
typedef struct st_bsp_init_nocache_info
{
    uint32_t * const p_base;
    uint32_t * const p_limit;
} bsp_mpu_nocache_info_t;

typedef struct st_bsp_init_info
{
    uint32_t zero_count;
    bsp_init_zero_info_t const * const p_zero_list;
    uint32_t copy_count;
    bsp_init_copy_info_t const * const p_copy_list;
    uint32_t nocache_count;
    bsp_mpu_nocache_info_t const * const p_nocache_list;
} bsp_init_info_t;

/***********************************************************************************************************************
 * Exported global variables
 **********************************************************************************************************************/

extern bsp_init_info_t const g_init_info;
/* These symbols are used for sau/idau configuration in a secure project */
extern uint32_t const * const gp_ddsc_DATA_FLASH_START;
extern uint32_t const * const gp_ddsc_DATA_FLASH_END;
extern uint32_t const * const gp_ddsc_FLASH_START;
extern uint32_t const * const gp_ddsc_FLASH_END;
extern uint32_t const * const gp_ddsc_FLASH_NSC;
extern uint32_t const * const gp_ddsc_RAM_START;
extern uint32_t const * const gp_ddsc_RAM_END;
extern uint32_t const * const gp_ddsc_RAM_NSC;

/***********************************************************************************************************************
 * Exported global functions (to be accessed by other files)
 **********************************************************************************************************************/
#endif   // BSP_LINKER_H
#ifdef BSP_LINKER_C
/***********************************************************************************************************************
 * Objects allocated by bsp_linker.c
 **********************************************************************************************************************/
/* DDSC symbol definitions */
#pragma section="__ddsc_DATA_FLASH_START"
BSP_DONT_REMOVE uint32_t const * const gp_ddsc_DATA_FLASH_START = (uint32_t const *) __section_begin("__ddsc_DATA_FLASH_START");
#pragma section="__ddsc_DATA_FLASH_END"
BSP_DONT_REMOVE uint32_t const * const gp_ddsc_DATA_FLASH_END = (uint32_t const *) __section_begin("__ddsc_DATA_FLASH_END");
#pragma section="__ddsc_FLASH_START"
BSP_DONT_REMOVE uint32_t const * const gp_ddsc_FLASH_START = (uint32_t const *) __section_begin("__ddsc_FLASH_START");
#pragma section="__ddsc_FLASH_END"
BSP_DONT_REMOVE uint32_t const * const gp_ddsc_FLASH_END = (uint32_t const *) __section_begin("__ddsc_FLASH_END");
#pragma section="__ddsc_FLASH_NSC"
BSP_DONT_REMOVE uint32_t const * const gp_ddsc_FLASH_NSC = (uint32_t const *) __section_begin("__ddsc_FLASH_NSC");
#pragma section="__ddsc_RAM_START"
BSP_DONT_REMOVE uint32_t const * const gp_ddsc_RAM_START = (uint32_t const *) __section_begin("__ddsc_RAM_START");
#pragma section="__ddsc_RAM_END"
BSP_DONT_REMOVE uint32_t const * const gp_ddsc_RAM_END = (uint32_t const *) __section_begin("__ddsc_RAM_END");
#pragma section="__ddsc_RAM_NSC"
BSP_DONT_REMOVE uint32_t const * const gp_ddsc_RAM_NSC = (uint32_t const *) __section_begin("__ddsc_RAM_NSC");
/* Zero initialization tables */
#pragma section="__ospi0_cs0_zero_nocache"
#pragma section="__ospi0_cs0_zero"
#pragma section="__ram_zero_nocache"
#pragma section="__ram_zero"
static const bsp_init_zero_info_t zero_list[] =
{
  {.p_base = (uint32_t *) __section_begin("__ospi0_cs0_zero_nocache"), .p_limit = (uint32_t *) __section_end("__ospi0_cs0_zero_nocache"),.type={.copy_64 = 0, .external = 1, .source_type = INIT_MEM_ZERO, .destination_type = INIT_MEM_OSPI0_CS0}},
  {.p_base = (uint32_t *) __section_begin("__ospi0_cs0_zero"), .p_limit = (uint32_t *) __section_end("__ospi0_cs0_zero"),.type={.copy_64 = 0, .external = 1, .source_type = INIT_MEM_ZERO, .destination_type = INIT_MEM_OSPI0_CS0}},
  {.p_base = (uint32_t *) __section_begin("__ram_zero_nocache"), .p_limit = (uint32_t *) __section_end("__ram_zero_nocache"),.type={.copy_64 = 0, .external = 0, .source_type = INIT_MEM_ZERO, .destination_type = INIT_MEM_RAM}},
  {.p_base = (uint32_t *) __section_begin("__ram_zero"), .p_limit = (uint32_t *) __section_end("__ram_zero"),.type={.copy_64 = 0, .external = 0, .source_type = INIT_MEM_ZERO, .destination_type = INIT_MEM_RAM}}
};
/* Load initialization tables */
#pragma section="__ospi0_cs0_from_qspi_flash"
#pragma section="__qspi_flash_init_ospi0_cs0_from_qspi_flash"
#pragma section="__ospi0_cs0_from_ospi0_cs1"
#pragma section="__ospi0_cs1_init_ospi0_cs0_from_ospi0_cs1"
#pragma section="__ospi0_cs0_from_data_flash"
#pragma section="__data_flash_init_ospi0_cs0_from_data_flash"
#pragma section="__ospi0_cs0_from_flash"
#pragma section="__flash_init_ospi0_cs0_from_flash"
#pragma section="__ram_from_qspi_flash"
#pragma section="__qspi_flash_init_ram_from_qspi_flash"
#pragma section="__ram_from_ospi0_cs1"
#pragma section="__ospi0_cs1_init_ram_from_ospi0_cs1"
#pragma section="__ram_from_data_flash"
#pragma section="__data_flash_init_ram_from_data_flash"
#pragma section="__ram_from_flash"
#pragma section="__flash_init_ram_from_flash"
static const bsp_init_copy_info_t copy_list[] =
{
  {.p_base = (uint32_t *) __section_begin("__ospi0_cs0_from_qspi_flash"), .p_limit = (uint32_t *) __section_end("__ospi0_cs0_from_qspi_flash"), .p_load = (uint32_t *) __section_begin("__qspi_flash_init_ospi0_cs0_from_qspi_flash"),.type={.copy_64 = 0, .external = 1, .source_type = INIT_MEM_QSPI_FLASH, .destination_type = INIT_MEM_OSPI0_CS0}},
  {.p_base = (uint32_t *) __section_begin("__ospi0_cs0_from_ospi0_cs1"), .p_limit = (uint32_t *) __section_end("__ospi0_cs0_from_ospi0_cs1"), .p_load = (uint32_t *) __section_begin("__ospi0_cs1_init_ospi0_cs0_from_ospi0_cs1"),.type={.copy_64 = 0, .external = 1, .source_type = INIT_MEM_OSPI0_CS1, .destination_type = INIT_MEM_OSPI0_CS0}},
  {.p_base = (uint32_t *) __section_begin("__ospi0_cs0_from_data_flash"), .p_limit = (uint32_t *) __section_end("__ospi0_cs0_from_data_flash"), .p_load = (uint32_t *) __section_begin("__data_flash_init_ospi0_cs0_from_data_flash"),.type={.copy_64 = 0, .external = 1, .source_type = INIT_MEM_DATA_FLASH, .destination_type = INIT_MEM_OSPI0_CS0}},
  {.p_base = (uint32_t *) __section_begin("__ospi0_cs0_from_flash"), .p_limit = (uint32_t *) __section_end("__ospi0_cs0_from_flash"), .p_load = (uint32_t *) __section_begin("__flash_init_ospi0_cs0_from_flash"),.type={.copy_64 = 0, .external = 1, .source_type = INIT_MEM_FLASH, .destination_type = INIT_MEM_OSPI0_CS0}},
  {.p_base = (uint32_t *) __section_begin("__ram_from_qspi_flash"), .p_limit = (uint32_t *) __section_end("__ram_from_qspi_flash"), .p_load = (uint32_t *) __section_begin("__qspi_flash_init_ram_from_qspi_flash"),.type={.copy_64 = 0, .external = 1, .source_type = INIT_MEM_QSPI_FLASH, .destination_type = INIT_MEM_RAM}},
  {.p_base = (uint32_t *) __section_begin("__ram_from_ospi0_cs1"), .p_limit = (uint32_t *) __section_end("__ram_from_ospi0_cs1"), .p_load = (uint32_t *) __section_begin("__ospi0_cs1_init_ram_from_ospi0_cs1"),.type={.copy_64 = 0, .external = 1, .source_type = INIT_MEM_OSPI0_CS1, .destination_type = INIT_MEM_RAM}},
  {.p_base = (uint32_t *) __section_begin("__ram_from_data_flash"), .p_limit = (uint32_t *) __section_end("__ram_from_data_flash"), .p_load = (uint32_t *) __section_begin("__data_flash_init_ram_from_data_flash"),.type={.copy_64 = 0, .external = 0, .source_type = INIT_MEM_DATA_FLASH, .destination_type = INIT_MEM_RAM}},
  {.p_base = (uint32_t *) __section_begin("__ram_from_flash"), .p_limit = (uint32_t *) __section_end("__ram_from_flash"), .p_load = (uint32_t *) __section_begin("__flash_init_ram_from_flash"),.type={.copy_64 = 0, .external = 0, .source_type = INIT_MEM_FLASH, .destination_type = INIT_MEM_RAM}}
};
/* nocache regions */
#pragma section="__ospi0_cs0_noinit_nocache"
#pragma section="__ospi0_cs0_zero_nocache"
#pragma section="__ram_noinit_nocache"
#pragma section="__ram_zero_nocache"
static const bsp_mpu_nocache_info_t nocache_list[] =
{
  {.p_base = (uint32_t *) __section_begin("__ospi0_cs0_noinit_nocache"), .p_limit = (uint32_t *) __section_end("__ospi0_cs0_zero_nocache")},
  {.p_base = (uint32_t *) __section_begin("__ram_noinit_nocache"), .p_limit = (uint32_t *) __section_end("__ram_zero_nocache")},
};

/* initialization data structure */
const bsp_init_info_t g_init_info =
{
    .zero_count  = sizeof(zero_list) / sizeof(zero_list[0]),
    .p_zero_list = zero_list,
    .copy_count  = sizeof(copy_list) / sizeof(copy_list[0]),
    .p_copy_list = copy_list,
    .nocache_count  = sizeof(nocache_list) / sizeof(nocache_list[0]),
    .p_nocache_list = nocache_list
};

#endif   // BSP_LINKER_C

/* UNCRUSTIFY-ON */
