# Known limitations

What the port does not do, what is untested, and what is known to be broken. Test runs are in
[TEST_RESULTS.md](TEST_RESULTS.md).

---

## 1. Before production

The shipped configuration is for development only. [README.md](README.md) §"Security status"
lists what must change before production; [DESIGN.md](DESIGN.md) §13 says how.

---

## 2. Crypto

### Accelerated

| Part | Engine | Accelerated |
|---|---|---|
| RA6M5 | SCE9 | AES (128/192/256, ECB/CBC/CTR), AES-GCM, CMAC, SHA-256, ECP and ECDSA, RSA |
| RA8M2 | RSIP-E50D | the same set, with the RSA key-generation exception below |

BL2 also hashes images on the engine rather than in software.

### In software, by choice

**AES-CCM runs in software**, because FSP's SCE9 CCM caps associated data at 110 bytes and
Protected Storage exceeds that. The AES block operation underneath is still accelerated.

### Unavailable

These are turned off in the accelerator configuration for both engines
(`platform/ext/accelerator/renesas/{sce9,rsip_e50d}/crypto_accelerator_config.h`):

| Algorithm | Why |
|---|---|
| `PSA_WANT_ALG_DETERMINISTIC_ECDSA` | neither engine implements RFC 6979; attestation signs with plain `PSA_ALG_ECDSA` |
| `PSA_WANT_ECC_SECP_R1_521` | RA6M5: SCE9 has no procedure. RA8M2: RSIP-E50D supports it; it is disabled by configuration and costs about 23 KB of secure code. To enable, delete the `#undef` in `rsip_e50d/crypto_accelerator_config.h` and re-run the PSA Arch crypto suite |
| `PSA_WANT_ECC_MONTGOMERY_255` | as P-521: impossible on RA6M5, disabled by configuration on RA8M2 |

**RSA-2048 plaintext key generation works on RA8M2 as of FSP 6.7.0**, and PSA Arch crypto test
216 passes on both toolchains. FSP superproject `f8a7fea3ca` added
`BSP_FEATURE_RSIP_RSIP_E50D_SUPPORTED` to the guards in `rsa_alt_process.c`, which until then
admitted only SCE7, SCE9 and RSIP-E51A.

The wrapped-key format is still closed. A wrapped key reaches the engine only under
`MBEDTLS_PSA_CRYPTO_ACCEL_DRV_C`, and nothing in this port defines it. FSP generates that macro
into `ra_cfg/arm/mbedtls/config.h`, which TF-M does not compile. `rsip_e50d_fsp_cfg.h` also holds
every `PSA_CRYPTO_CFG_*_FORMAT` at plaintext, so the wrapped entries of the engine lookup tables
are not even built.

A vendor-defined key type therefore returns `PSA_ERROR_NOT_SUPPORTED`. Enabling the wrapped
path takes three changes, and they have to move together: define the macro, set the wrapped bit
in the format macros, and build the vendor driver - `vendor.c` for RSA key creation,
`aes_vendor.c` for symmetric, `asymmetric_vendor.c` for ECC. Nothing else has to be replaced:
the PSA core this port compiles is already FSP's patched `library/`, not upstream's, so the
deviations the vendor driver depends on are present (D161). None of the three is done or tested
here.

Importing a plaintext RSA-2048 key works, and every other RSA-2048 operation works on both
parts.

### Untested

**ECDSA P-384 is built but untested.** Its regression test (`TFM_S/NS_CRYPTO_TEST_1056`)
self-skips on platforms without Arm CryptoCell and still reports PASSED. Test P-384 yourself
before relying on it.

**FSP 6.7's `mbedtls_aes_crypt_ctr()` mishandles partial blocks** (it ignores `nc_off` and
`stream_block`). PSA cipher calls never reach it with a partial block, so the PSA suites pass;
direct Mbed TLS callers are affected and no suite here covers them.

---

## 3. Boot and upgrade

**The MCUboot upgrade path cannot run on RA8M2 in this release.** Each secondary slot is one
erase sector, too small to hold an image, so both update launches refuse to flash. The earlier
runs - install confirmed on both toolchains, secondary erase on GCC - were made on the previous
layout ([TEST_RESULTS.md](TEST_RESULTS.md) §4). The path has never run on RA6M5 or RA6E1.

Images signed at one `MCUBOOT_ALIGN_VAL` are rejected by a BL2 built at another; see
[CONFIGURATION.md](CONFIGURATION.md).

On RA8M2, image 0's secondary slot sits below its primary; see
[RA8M2_SOLUTION.md](RA8M2_SOLUTION.md).

**Firmware Update is off and untested** (`TFM_PARTITION_FIRMWARE_UPDATE=OFF`). Enabling it brings
TFMV-9 into scope; see [README.md](README.md) §"Security status" item 8.

**A passing attestation suite does not prove measured boot**: with no software components
recorded the token still verifies. Confirm by reading the boot record
([TEST_RESULTS.md](TEST_RESULTS.md) §5).

---

### The generated MCUboot tree ships MCUboot's test keys

Each bootloader project carries `ra/mcu-tools/MCUboot/`, which RASC generates, and that tree
includes MCUboot's own published test keys - `root-ec-p256.pem`, `root-rsa-2048.pem`,
`enc-*-priv.pem` and the `root-mldsa-*.pem` set, 12 files per project. They are upstream
MCUboot's, not generated here, and they are byte-identical across all nine bootloader projects,
five in the e2 set and four under `rasc/`.

**Nothing in this port uses them.** No build file references one, and `rm_mcuboot_port` is not
built ([DESIGN.md](DESIGN.md) §5). Signing uses `MCUBOOT_KEY_S` and `MCUBOOT_KEY_NS`, and BL2
verifies against the arrays in `bl2/ext/mcuboot/keys.c` ([DESIGN.md](DESIGN.md) §13.1). A
secret scanner will flag them because they are private keys in a public repository; they
disclose nothing, because they are already published upstream.

---

## 4. Open hazards

### Never build `bl2_bin` on its own

The full build re-emits and checks a safe flat binary. Building the `bl2_bin` target alone writes
the coalesced image (about 16.8 MB) that destroyed two boards. Flashing rule:
[GETTING_STARTED.md](GETTING_STARTED.md) §6; mechanism: [DESIGN.md](DESIGN.md) §8.4.

### Do not launch from `e2_baseline/`

Every shipped launch keeps `setTZBoundaries` false for every probe
([GETTING_STARTED.md](GETTING_STARTED.md) §6). The two `Debug_SSD` launches in `e2_baseline/`
keep `true` because they show unmodified e2 output.

### The two project sets are built from different FSP packs

`rasc/` is FSP `6.7.0`; the e2 projects at the top level are `6.7.0-beta0+20260925.818e720c`.
The difference is not cosmetic. The beta pack lacks `BSP_FEATURE_RSIP_RSIP_E50D_SUPPORTED` in
`rsa_alt_process.c`, so an RA8M2 secure image built from the e2 set has no RSA-2048 plaintext
key generation, is about 19 KB smaller, and fails PSA Arch crypto test 216 — which passes on the
RASC set. [TEST_RESULTS.md](TEST_RESULTS.md) describes the RASC route only. Regenerate the e2
projects at 6.7.0 before treating the two as equivalent.

### Secure-slot space

The signed image nearly fills the slot, but that does not limit added code; the secure region
does. Figures and method: [CONFIGURATION.md](CONFIGURATION.md) §6.

---

## 5. Debug and logging

**RTT**: each image has its own control block at a per-build address
([GETTING_STARTED.md](GETTING_STARTED.md) §6). A capture can truncate silently: output that stops
after a result line is the capture, not a hang.

**Only four launches load what the application scripts build**: `ra6m5_TFM_sce9_{gcc,iar}` and
`ra8m2_TFM_app_{gcc,iar}`. Every other launch flashes its own tree under `C:\b`, not your
build, so running an application build and then one of those flashes different images or
fails on missing files ([GETTING_STARTED.md](GETTING_STARTED.md) §6). RA6M5 launches take debug symbols from the e2
project's `Debug/ra6m5_gcc_nonsecure.elf`, not the flashed image. 44 of the 47 name their
images by absolute path under `C:\b`, which is why the build scripts default there. None carries a
path from the author's home directory: e2 writes the I/O-register file and the source-lookup
directory itself on first debug.

---

## 6. Platform scope

Part status: [README.md](README.md). RA6M4 is not part of this delivery.

**GCC and IAR projects target different boards.** RA8M2: `ra8m2_ek` (GCC), `ra8m2_ek_v2` (IAR).
RA6M5: `RA6M5_2 CK` (GCC), `RA6M5 CK` (IAR), which changes the security attribution of 16 pins.
Both pass on hardware; regenerating one set against the other's board changes the BSP.

---

## 7. Planned work

- **TF-M 2.3 and Mbed TLS v4**, after FSP migrates to Mbed TLS v4.1. Until then the port is TF-M
  v2.2.0 with FSP's Mbed TLS 3.6.6.
- **RASC-generated projects.** Four solutions ship under `rasc/`, covering both parts and both
  toolchains, and a clone builds from them with no e2 studio
  ([GETTING_STARTED.md](GETTING_STARTED.md) §4). What is unresolved is debugging, because RASC
  projects cannot be imported into e2 studio, and the pack divergence below. Retiring the e2
  set is not planned yet.
- **Suites never run** (Firmware Update, SLIH above isolation 1, PSA Arch Firmware Framework):
  [TEST_RESULTS.md](TEST_RESULTS.md) §9.
