# Getting started

Clone to a running board — bootloader, secure and non-secure images — on an EK-RA8M2 or CK-RA6M5
V2, with either toolchain. Allow about an hour, mostly tool installation.

> **This builds a development configuration; do not deploy it unchanged.** [README.md](README.md)
> §"Security status" lists why; [DESIGN.md](DESIGN.md) §13 gives each remedy.

---

## 1. What you are building

Three images, flashed to one part:

| Image | What it is |
|---|---|
| `bl2` | MCUboot. Verifies and chainloads the other two. Lives at the base of flash. |
| `tfm_s` | The secure image — TF-M itself plus the crypto, storage and attestation services. |
| `tfm_ns` | The non-secure application. Either the port's demo app or a test suite. |

The two repositories are described in [README.md](README.md); why the e2 projects are generated
rather than edited is [DESIGN.md](DESIGN.md) §1.

---

## 2. Prerequisites

Tested versions:

| Tool | Version | Notes |
|---|---|---|
| e2 studio + RASC | FSP 6.7.0-beta0 | needed even for command-line builds (§4) |
| Arm GNU Toolchain | 13.2.rel1 | `set GCC_BIN=<install>\bin` |
| IAR EWARM | 10.10.2 | optional; `set IAR_BIN=<install>\arm\bin` |
| CMake / Ninja | 4.1.1 / 1.13.1 | |
| Python | 3.13 | `python -m pip install -r trusted-firmware-m\tools\requirements.txt` |
| J-Link | current | on-board on both boards |
| VS Build Tools | 2019 | PSA Arch builds only; `set MSVC_VARS=<path>\vcvars64.bat` |

Other variables: [scripts/README.md](scripts/README.md) §"Environment variables". Hardware:
EK-RA8M2 or CK-RA6M5 V2 and a USB cable.

---

## 3. Clone

Build trees must sit on a short path - the scripts use `C:\b\`. A deep one fails partway
through the Mbed TLS overlay clone with `Filename too long` (§8).

```bat
cd C:\Users\<you>\Documents\GitHub

git clone https://github.com/renesas/trusted-firmware-m.git
git clone https://github.com/renesas/ra_fsp_cmake_tfm.git

rem  Only needed for the test-suite builds in §7
git clone https://git.trustedfirmware.org/TF-M/tf-m-tests.git
git clone https://github.com/renesas/psa-arch-tests.git
```

Check out the revisions the results were produced on. **Do not work from the default
branches**: `trusted-firmware-m` defaults to `add-ra6m4-support`, which carries no RA6M5 or
RA8M2 port.

```bat
cd trusted-firmware-m && git checkout v0.1.0-beta.3         && cd ..
cd ra_fsp_cmake_tfm   && git checkout v0.1.0-beta.3         && cd ..
cd tf-m-tests         && git checkout e0a433c               && cd ..
cd psa-arch-tests     && git checkout renesas-ra-tfm-2.2.0  && cd ..
```

The port's two repositories carry the same tag, so they move together. The two test
repositories are pinned rather than tagged: neither is released by this port, and those are the
revisions [TEST_RESULTS.md](TEST_RESULTS.md) was measured against.

Use the Renesas `psa-arch-tests` fork at that tag: upstream lacks the `renesas_ra` target and the
patches the results depend on.

TF-M downloads MCUboot and Mbed TLS on the first configure, so the first build needs network
access and is slower.

---

## 4. Choose a project set

The TF-M build reads the generated flash layout — `bsp_linker_info.h` and the
`memory_regions`/`fsp_gen` fragments — and the repository carries two project sets that supply
it. Pick one and point `FSP_CMAKE` at it.

**RASC CMake projects, under `rasc/` — nothing to build first.** RASC writes the layout to each
project root when it generates, with no compile, and those copies are tracked. Set `FSP_CMAKE` to
the solution directory and the scripts find the three projects inside it:

```bat
set FSP_CMAKE=C:/Users/<you>/Documents/GitHub/ra_fsp_cmake_tfm/rasc/ra8m2_gcc
```

Every result in [TEST_RESULTS.md](TEST_RESULTS.md) was captured from these projects.

**e2 studio projects, at the top level — build them in e2 first.** This is the default when
`FSP_CMAKE` is unset. These projects write the layout only to `<project>/Debug/`, and only a
build puts it there; regenerating is not enough, and the standalone Smart Configurator does not
do it.

> ⚠ **The two sets are not interchangeable.** `rasc/` carries FSP `6.7.0`; the e2 projects
> carry `6.7.0-beta0+20260925.818e720c`. The beta pack has no RSA-2048 plaintext key generation
> for RSIP-E50D, so an e2-built RA8M2 secure image is about 19 KB smaller and **fails PSA Arch
> crypto test 216**, which passes on the RASC set. Regenerate the e2 projects at 6.7.0 before
> comparing results from the two routes.

A project that somehow holds both a root copy and a `Debug/` copy is a configure error, not a
silent choice: the build compares the `BSP_PARTITION_*` defines and stops if they disagree. Each
configure reports which directory it took the layout from.

1. In e2 studio, `File → Import → Existing Projects into Workspace`, and select the
   **repository root**. The solution folders hold only `solution.xml`; the projects themselves
   are siblings of them. Tick your part's solution and its three sub-projects, and **untick
   everything under `e2_baseline/`** — those carry the same project names and e2 will not
   import both.

   | Part | GNU solution | Sub-projects | IAR solution |
   |---|---|---|---|
   | RA8M2 | `ra8m2_gcc` | `ra8m2_gcc_mcuboot`, `ra8m2_gcc_CPU0_secure`, `ra8m2_gcc_CPU0_nonsecure` | `ra8m2_iar` |
   | RA6M5 | `ra6m5_gcc` | `ra6m5_gcc_mcuboot`, `ra6m5_gcc_secure`, `ra6m5_gcc_nonsecure` | `ra6m5_iar` |

   **Tick `e2_debug` too.** It holds every debug launch - 44 of them, covering both parts and
   both toolchains. It is a debug-only project with an empty `buildSpec`, so e2 never builds
   it. Each launch names every image and its symbols by absolute path into the TF-M build
   tree, so no launch depends on an e2 `.elf`.

2. Build each sub-project (`Project → Build All`). Ignore the resulting `.elf` files; only the
   generated headers matter here.

3. Confirm the file exists before going on:

   ```bat
   dir <secure project>\Debug\bsp_linker_info.h    rem  ra6m5_gcc_secure, ra8m2_gcc_CPU0_secure, or the _iar_ equivalent
   ```

If it is missing, the e2 build did not finish; every later step fails without saying why.

### Rebuilding a RASC solution after a configuration change

**A clone needs none of this.** The layout files under `rasc/` are tracked, so the firmware
builds against them as they stand. You rebuild a solution only after changing its
configuration — adding a module, or moving the memory map. For that:

```bat
set RASC_EXE_PATH=C:\Renesas\RA\sc_v2026-10.1_fsp_v6.7.0\eclipse\rasc.exe
set ARM_IAR_TOOLCHAIN_PATH=C:\iar\ewarmc-10.10.2\arm\bin

cd rasc\<solution>\<solution>     rem  e.g. rasc\ra6m5_iar\ra6m5_iar
cmake --preset DebugCI
cmake --build --preset DebugCI
```

Both variables are required; `CMakePresets.json` guards the preset on each one matching `.+`.
A missing one disables the preset, and the error names neither variable:
`CMake Error: Could not use disabled preset "DebugCI"`. `set` lasts only for that console
window. The commands also run in the inner `<solution>\<solution>` folder; the outer one
holds the four projects and no CMake files, and starting there gives
`Could not read presets ... File not found: ...\CMakePresets.json`.
`ARM_IAR_TOOLCHAIN_PATH` is the toolchain's `bin` folder, and GCC projects read
`ARM_GCC_TOOLCHAIN_PATH` instead. `RASC_EXE_PATH` is the executable, and it has to be a Smart
Configurator carrying the pack the projects were generated against: an older one stops at the
first step with `FSP version 6.7.0 is not installed` in `build/<cfg>/rasc_cmd_log.txt`. The
generated `README.md` names the build presets `Debug` and `Release`; in the emitted set they
are `DebugCI` and `ReleaseCI`.

Build the whole chain once before changing any project in it. Each project's smart bundle is
generated from that project's linked `.elf`, by `rasc --gensmartbundle` as a post-build step,
so no bundle can exist before a build, and the next project in the chain consumes it. The
generated solution `CMakeLists.txt` keeps its three `add_subdirectory` lines commented with
"enable only if you have smart bundle files generated already", and builds through
`ExternalProject_Add` in a fixed order instead: solution bundle, bootloader, secure,
non-secure.

Rebuild the whole chain after any configuration change. Adding a module, or any RASC
regenerate, leaves the bundles from the previous build in place. **A stale bundle carries the
previous TrustZone attribution, and nothing warns.** The build does not notice on its own:
`ExternalProject_Add` marks each project done with a stamp file, so a second
`cmake --build --preset DebugCI` reports only the solution-bundle target and compiles nothing.
Delete the four build trees first, then configure and build again:

```bat
rem  from the folder that holds all four projects, e.g. rasc\ra6m5_iar
rd /s /q ra6m5_iar\build
rd /s /q ra6m5_iar_mcuboot\build
rd /s /q ra6m5_iar_secure\build
rd /s /q ra6m5_iar_nonsecure\build

cd ra6m5_iar
cmake --preset DebugCI
cmake --build --preset DebugCI
```

The Smart Configurator GUI cannot stand in for this. A generate from it rewrites `ra_gen/`,
`ra_cfg/` and the FSP sources under `ra/`. It writes no bundle, because only the
`rasc --gensmartbundle` post-build step does.

---

## 5. Build the firmware

Each script builds BL2 + the secure image, installs the SPE interface into `api_ns\`, then
builds the non-secure image against it. There is one script per part and toolchain:

```bat
cd C:\Users\<you>\Documents\GitHub\ra_fsp_cmake_tfm

scripts\app_build_ra6m5_gcc.bat
scripts\app_build_iar.bat
scripts\app_build_ra8m2_gcc.bat
scripts\app_build_ra8m2_iar.bat
```

`app_build_iar.bat` is RA6M5's. Run each bare: the defaults below are the trees the §6 launches
flash.

| Part | Toolchain | Secure build | Non-secure build |
|---|---|---|---|
| RA6M5 | GNU | `C:\b\m5g` | `C:\b\m5gns` |
| RA6M5 | IAR | `C:\b\m5i` | `C:\b\m5ins` |
| RA8M2 | GNU | `C:\b\m2g` | `C:\b\m2gns` |
| RA8M2 | IAR | `C:\b\m2app` | `C:\b\m2appns` |

All trees are under `C:\b\` because a launch names every image by absolute path; delete a tree to
force a clean build. The build type is fixed per part and toolchain, and the scripts set it
([CONFIGURATION.md](CONFIGURATION.md) §1).

**Read the build output, not only the exit code:** the install step prints the option-memory
brick guard's result.

Where the images land, with RA8M2 GNU as the example:

```
C:\b\m2g\bin\bl2.elf                   the bootloader  (flash THIS, see §6)
C:\b\m2g\bin\tfm_s_signed.bin          the secure image
C:\b\m2gns\bin\tfm_ns_signed.bin       the non-secure image
```

---

## 6. Flash and run

### Program the TrustZone boundaries first — once per board

Once per board, before the first flash, set the boundaries with the Renesas Device Partition
Manager (e2 studio, `Run → Renesas Debug Tools`). Enter the six per-part values, in KB, from:

| Part | Values |
|---|---|
| RA6M5 | [RA6M5_SOLUTION.md](RA6M5_SOLUTION.md) |
| RA8M2 | [RA8M2_SOLUTION.md](RA8M2_SOLUTION.md) |

The part must be in the SSD lifecycle state for RDPM to write the boundaries; a part in a
locked state refuses, and the recovery is a lifecycle transition rather than a retry.

**RDPM erases both code flash and data flash.** Reflash all three images afterwards. The step
repeats only if you change the layout, which is
[RECONFIGURING_THE_LAYOUT.md](RECONFIGURING_THE_LAYOUT.md).

### The launches

In e2: `Run → Debug Configurations…`, pick a launch, `Debug`. Every launch is in
`e2_debug/`, named `<part>_TFM_<suite>_<toolchain>`.

| Runs | RA6M5 | RA8M2 |
|---|---|---|
| the application §5 builds | `ra6m5_TFM_sce9_{gcc,iar}` | `ra8m2_TFM_app_{gcc,iar}` |
| the application with software ciphers | `ra6m5_TFM_swCrypto_gcc` | — |
| the regression suite, no interrupt tests | `ra6m5_TFM_regression_{gcc,iar}` | — |
| the regression suite with FLIH interrupt tests | `ra6m5_TFM_flih_gcc` | `ra8m2_TFM_flih_{gcc,iar}` |
| the same with SLIH | `ra6m5_TFM_slih_{gcc,iar}` | — |
| FLIH at isolation 2 and 3 | `ra6m5_TFM_flih_L{2,3}_{gcc,iar}` | `ra8m2_TFM_flih_L{2,3}_{gcc,iar}` |
| FLIH at isolation 1 on the IPC backend | `ra6m5_TFM_flih_L1ipc_gcc` | `ra8m2_TFM_flih_L1ipc_gcc` |
| PSA Arch crypto, attestation, storage | `ra6m5_TFM_test_{crypto,attestation,storage}_{gcc,iar}` | `ra8m2_TFM_test_{crypto,attestation,storage}_{gcc,iar}` |
| the MCUboot secondary-slot upgrade | — | `ra8m2_TFM_update_{gcc,iar}` |

Gaps in the table are real coverage gaps ([TEST_RESULTS.md](TEST_RESULTS.md) §9).

> **Only the first row flashes what §5 builds.** Every other launch expects its own tree; build
> it with the script in §7 (for the FLIH row:
> `scripts\reg_build_gcc.bat C:\b\m2gflih C:\b\m2gflihns ra8m2 flih 1 SFN`), or retarget a launch
> with `scripts\mk_level_launch.py`.

### Two safety rules

> **Flash `bl2.elf`, `.hex` or `.srec`, never `bl2.bin`:** a flat binary writes the option words
> at the wrong addresses and can brick the part ([DESIGN.md](DESIGN.md) §8.4).

> **Keep `setTZBoundaries` false** for every probe key (`...jlink.` and `...e2lite.`), or the
> debugger reprograms the boundaries from the launched project's symbols and gets them wrong
> against BL2. Every shipped launch does; never launch from `e2_baseline/`
> ([DESIGN.md](DESIGN.md) §7.2).
> Check an unfamiliar launch with `findstr setTZBoundaries <launch>`.

Also leave the J-Link options to erase code flash and data flash **on download** enabled
(`eraseRomOnDownload`, `eraseDataRomOnDownload`). **A stale ITS/PS area survives a reflash** and makes the storage suites fail in ways that look like code faults.

### Pre-flash verification — run on every new build

Run both checks on every image you are about to flash; a clean `.srec` proves neither
([DESIGN.md](DESIGN.md) §8.4 explains the failure). Check one — the option words are in discrete
segments:

```bat
set READELF=arm-none-eabi-readelf
set GUARD=..\trusted-firmware-m\platform\ext\target\renesas\common\check_ofs.py

rem  RA6M5
python %GUARD% --ra6-default --max-word 0x10 --require-segments ^
  C:\b\m5g\bin\bl2.axf

rem  RA8M2
python %GUARD% --max-word 4 --require-segments ^
  --region 0x02c9f040:0x02c9f280 --region 0x12c9f4c0:0x12c9f680 ^
  --region 0x02e07600:0x02e07698 --region 0x02e17700:0x02e17924 ^
  --region 0x12e17780:0x12e17800 C:\b\m2g\bin\bl2.axf
```

A pass names every segment it found:

```
bl2.axf        OK - 3 discrete OFS segment(s): 0x0100A100(4B), 0x0100A200(4B), 0x0100A280(4B)
PASS: OFS is in discrete per-word segments within the given region(s).
```

`--require-segments` makes a wrong-part argument set fail instead of printing `CLEAN`. The check
works for both toolchains.

Check two — the words hold the expected values. Dump by address; IAR renames the sections, so
`-j .option_setting_*` prints nothing.

```bat
rem  RA6M5
arm-none-eabi-objdump -s --start-address=0x0100a100 --stop-address=0x0100a2d0 bl2.axf

rem  RA8M2
arm-none-eabi-objdump -s --start-address=0x02c9f040 --stop-address=0x02c9f280 bl2.axf
```

`objdump -s` prints bytes in memory order, so each word reads reversed from its register
value. Both toolchains produce these bytes:

| Part | Address | Word | Bytes as dumped |
|---|---|---|---|
| RA6M5 | `0x0100A100` | OFS0 | `ffffffff` |
| RA6M5 | `0x0100A200` | OFS1_SEC | `fffdffff` |
| RA6M5 | `0x0100A280` | OFS1_SEL | `f8f8ffff` |
| RA8M2 | `0x02C9F040` | OFS0 | `ffffffff` |
| RA8M2 | `0x02C9F044` | OFS2 | `efffffff` |
| RA8M2 | `0x02C9F0C0` | OFS1_SEC | `fffffffd` |
| RA8M2 | `0x02C9F0C4` | OFS3_SEC | `ffffffff` |
| RA8M2 | `0x02C9F120` | OFS1_SEL | `00000000` |
| RA8M2 | `0x02C9F124` | OFS3_SEL | `00000000` |

Optional, on an unfamiliar board: `-D<PART>_BL2_HALT_AT_MAIN=ON` stops BL2 at `main()` (the image
does not boot) so you can read `DLMMON` — `0x400E002C` on RA6M5, `0x40204038` on RA8M2.
Reading the other part's address returns an unrelated register rather than an error.
`FAWMON`/`FSPR` are not implemented on these parts.

### Seeing the output

Console output goes over SEGGER RTT, not a UART. Each image has its own control block and
**the address moves on every rebuild**, so read it rather than reusing a remembered value:

```bat
arm-none-eabi-nm C:\b\m2gns\bin\tfm_ns.axf | findstr " _SEGGER_RTT$"

rem  under IAR, ielfdumparm reads the same symbol out of the ELF
ielfdumparm --symbols C:\b\m2ins\bin\tfm_ns.out | findstr " _SEGGER_RTT$"
```

Point J-Link RTT Viewer at that address.

BL2's log: the secure image wipes BL2's control block at chainload, so set a breakpoint in BL2,
attach the viewer at BL2's address while halted, then run.

### What a good run looks like

RA8M2; RA6M5 prints a chainload offset of `0xa0000`.

```
[INF] Starting bootloader
[INF] Bootloader chainload address offset: 0x68000
[INF] Image version: v2.2.0
Booting TF-M v2.2.0+...
[Sec Thread] Secure image initializing!
TF-M isolation level is: 0x00000001
[INF][Crypto] Init HW accelerator... complete.
Non-Secure system starting...
```

---

## 7. Test-suite builds

Test builds use profile_large, isolation 3 and IPC, so they have their own scripts and trees:

```bat
rem  PSA Arch: one secure image, one NS app per suite. Third argument = part (default ra6m5).
scripts\psa_arch_spe.bat  C:\b\m2cry   CRYPTO ra8m2
scripts\psa_arch_ns.bat   C:\b\m2cryns C:\b\m2cry\api_ns CRYPTO

rem  Regression (tf-m-tests). Fourth argument = IRQ suite.
scripts\reg_build_iar.bat C:\b\m2iflih C:\b\m2iflihns ra8m2 flih
```

Suites: `CRYPTO`, `INITIAL_ATTESTATION`, `STORAGE`, `PROTECTED_STORAGE`,
`INTERNAL_TRUSTED_STORAGE`. `psa_arch_ns.bat` loads the Visual Studio environment itself
(`MSVC_VARS`); use `scripts\vs_build.bat <dir>` only to rebuild an existing PSA Arch tree by
hand.

Full detail, build-tree naming and the RTT guidance: [scripts/README.md](scripts/README.md).

---

## 8. When it does not work

[TROUBLESHOOTING.md](TROUBLESHOOTING.md) is indexed by symptom. The ones most likely to hit you
on a first build:

| Symptom | Cause |
|---|---|
| `bsp_linker_info.h: No such file` | §4 — the e2 solution was not built |
| `Filename too long` on `3rdparty/everest/...` | build directory path too deep; use `C:\b\` |
| `C1083: stdio.h` in a PSA Arch build | Visual Studio environment not found: set `MSVC_VARS` (§2) |
| `INVALID CONFIG: TFM_SPM_DEBUG_TRACE AND ... _SILENCE` | non-Debug build with SPM trace on: pass `-DTFM_SPM_LOG_LEVEL=TFM_SPM_LOG_LEVEL_DEBUG` or `-DTFM_SPM_DEBUG_TRACE=OFF` ([CONFIGURATION.md](CONFIGURATION.md)) |
| Nothing on RTT | wrong control-block address (it moves every build), or BL2 — see §6 |
| `region CODE_RAM overflowed` | RA6M5 only: raise `S_RAM_CODE_SIZE` ([CONFIGURATION.md](CONFIGURATION.md) §7) |

---

## 9. Where to go next

Read [DESIGN.md](DESIGN.md) §1, then [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
[README.md](README.md) §"The documents" maps every other document to the task it serves.

For the background rather than the procedure, [docs/learning/](docs/learning/README.md) is an
optional course on privilege, TrustZone and TF-M on RA.
