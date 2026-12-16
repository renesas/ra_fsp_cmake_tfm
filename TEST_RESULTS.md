# Test results — every hardware run, with its result and its source

What has run on hardware, per part and toolchain; §9 lists what has never run. Each result cites
the [DECISIONS.md](DECISIONS.md) entry that recorded it.

---

## How to read this

"Pass" means both the secure and non-secure suites completed with zero failures and both logs
were read back; partial captures are labelled in the cell. Counts read as secure +
non-secure: on RA6M5 they are 8 + 7 at isolation 1 with SFN, and 9 + 7 for every other
configuration, and the RA8M2 IAR cells match those counts. The RA8M2 GNUARM cells record a
verdict without counts. PSA Arch tallies read pass / fail / skip.

### What makes a result citable

Every RA6M5 cell and every RA8M2 IAR cell below was captured by `scripts/hw_run.py` under the
rules that follow. A cell from an earlier capture is not comparable.

- The RTT offsets are cleared at a halted core, so no log can carry the previous run's output
  ([D172]).
- The flashing session holds the core until the capture has attached, then starts it ([D173]).
- A log counts as complete only when it carries both its own start marker and its
  end-of-suites marker.
- A block that boots and runs no tests reads `NO TESTS`. That is the correct result for the
  secure half of a PSA Arch run, which has no secure suites.
- On a partitioned RA8M2 the erase stops at the boundary read from `CFSAMONA`, and a device whose
  partition is absent or disagrees with the launch is refused before anything is flashed
  ([D175]).

Two bench faults are repeated rather than recorded, because neither comes from the port: the
probe link drops mid-erase, and a capture attaches cleanly and reads nothing. A cycle that ends
either way is repeated, up to three attempts. A test failure is a result and is never repeated.
**The flashing session exits 0 even when erasing fails**, so its own output is read for the
failure rather than its exit code ([D173]).

---

## 1. TF-M regression suite (`tf-m-tests`), by isolation level

**The L1 + SFN column is the configuration the build scripts produce.** Every cell in it
predated the isolation-HAL move. Both RA6M5 cells and the RA8M2 IAR cell have since been re-run
against the current tree ([D173], [D174]); the RA8M2 GNUARM cell is still marked
`pass (pre-change)`. That run did pass, but against a secure image whose isolation HAL was
compiled into `platform_s` rather than `tfm_spm`.

The RA8M2 IAR row was re-run on 2026-12-16 against the repartitioned layout, which moved the
secure slot to `0x28000` and widened both primaries ([D174]). Those cells last passed under the
previous FSP pack ([D105], [D118], [D119]); under 6.7.0 the secure images grew about 19 KB and
three of them could not be linked at all until the repartition.

Every RA6M5 cell and every RA8M2 IAR cell below rests on a capture taken under the rules above
([D172], [D173], [D175]). The counts are from logs whose isolation level and process model were
read out of the log itself.
The two toolchains produce logs of identical length for every configuration they share, which
is the only independent check that both run the same suites to the same end ([D173]).

| | L1 + SFN | L1 + IPC | L2 | L3 |
|---|---|---|---|---|
| RA6M5 GNUARM | pass, 8 secure + 7 non-secure ([D173]) | pass, 9 + 7 ([D173]) | pass, 9 + 7 ([D173]) | pass, 9 + 7 ([D173]) |
| RA6M5 IAR | pass, 8 secure + 7 non-secure ([D173]) | no tree exists | pass, 9 + 7 ([D173]) | pass, 9 + 7 ([D173]) |
| RA8M2 GNUARM | pass (pre-change) ([D095]) | pass ([D116] §1) | pass ([D115] §1) | secure partial ([D115] §1), non-secure pass ([D116] §3) |
| RA8M2 IAR | pass, 8 secure + 7 non-secure ([D174]) | no tree exists | pass, 9 + 7 ([D174]) | pass, 9 + 7 ([D174]) |

Two tf-m-tests crypto cases pass without testing: 1056 (P-384) self-skips off CryptoCell, so
P-384 is untested; 1044/1045 (deterministic ECDSA) run verification only. Both still apply to
every cell above and are reported with the result ([D173]).

### The shipped application chain

`ra6m5_TFM_sce9_iar` runs the application of [GETTING_STARTED.md](GETTING_STARTED.md) §5 in
place of `tf-m-tests`: `ns_app` and a smoke test that calls each secure service once. It
passed, banner through `[NS] ==== ALL PASSED ====` ([D173]). One call per service, happy path
only; it is not a suite.

Two RA6M5 launches did not run, because neither tree is built and `hw_run.py` refuses a launch
whose images are absent: `ra6m5_TFM_sce9_gcc` and `ra6m5_TFM_swCrypto_gcc`.

`ra8m2_TFM_app_iar` ran the same smoke test and passed ([D174]). The RA8M2 GNUARM application
launch has still never run.

---

## 2. PSA Arch suites

All of these ran at `profile_large`, isolation 3, with the IPC backend.

Runs used the `psa-arch-tests` fork at tag `renesas-ra-tfm-2.2.0`
([GETTING_STARTED.md](GETTING_STARTED.md) §3); an unpatched tree is not comparable.

| Suite | RA6M5 GCC | RA6M5 IAR | RA8M2 GCC | RA8M2 IAR |
|---|---|---|---|---|
| crypto (64 tests) | 63 / 0 / 1 ([D046], re-run [D173]) | 63 / 0 / 1 ([D046], re-run [D173]) | 62 / 1 / 1 ([D097], [D099]) | 63 / 0 / 1 ([D174]) |
| attestation | 1 / 0 / 0 ([D046], re-run [D173]) | 1 / 0 / 0 ([D046], re-run [D173]) | 1 / 0 / 0 — see §7 | 1 / 0 / 0 ([D105], re-run [D174]) |
| storage, ITS + PS (17 tests) | 11 / 0 / 6 ([D046], re-run [D173]) | 11 / 0 / 6 ([D046], re-run [D173]) | 11 / 0 / 6 ([D097]) | 11 / 0 / 6 ([D105], re-run [D174]) |

The six RA6M5 cells were re-run on 2026-12-15 against the current tree: crypto and storage
returned the same tallies, and attestation passed ([D173]). The three RA8M2 IAR cells were
re-run on 2026-12-16 against the repartitioned layout; storage and attestation returned the same
tallies and crypto gained its one outstanding failure as a pass ([D174]). The secure half of each
of those runs reads `NO TESTS`, which is correct: these suites run from the non-secure side. The
skips are the suites' own and are not read as passes.

**Isolation 3 was configured, not enforced, in these runs:** the level-3 MPU table was not
exercised (first exercised by the §1 L3 runs).

### The skips, and the one failure now closed

| | What it is | Status |
|---|---|---|
| crypto 216, RA8M2 only | `psa_generate_key` check 4, RSA-2048, returned `-134` | **closed under FSP 6.7.0.** Superproject `f8a7fea3ca` adds `BSP_FEATURE_RSIP_RSIP_E50D_SUPPORTED` to the plaintext guards in `rm_psa_crypto/rsa_alt_process.c`, and the check now passes on RA8M2 IAR ([D174], closing [D160] and [D111]). Not yet re-run under GNUARM |
| crypto 252, both parts | deterministic ECDSA, code `0x2d` | FSP does not support RFC 6979, by design ([D038]) |
| storage 411, 412, 413, 415, 416, 417 | `psa_ps_create` / `psa_ps_set_extended`, code `0x2b` | optional PSA APIs TF-M does not implement. Test 414 passes by confirming they refuse ([D097]) |

---

## 3. Interrupt handling: FLIH and SLIH

| | FLIH | SLIH |
|---|---|---|
| RA6M5 GNUARM | pass at L1 ([D070], [D072], re-run [D173]), and at L1+IPC, L2 and L3 as part of §1 | pass at L1 only ([D072], re-run [D173]) |
| RA6M5 IAR | pass at L1 ([D070], [D072], re-run [D173]), and at L2 and L3 as part of §1 | pass at L1 only ([D072], re-run [D173]) |
| RA8M2 GNUARM | pass at every level in §1 | **never run** |
| RA8M2 IAR | pass at every level in §1 | **never run** |

`TFM_NS_IRQ_TEST_FLIH_1101` and `_1102` are included in every §1 cell that reads "pass".

SLIH has run only on RA6M5 at isolation 1 (`ra6m5_TFM_slih_{gcc,iar}`); see §9.

---

## 4. MCUboot upgrade path

Only RA8M2 has run the upgrade path, and **both runs below are historical.** They predate the
repartition that cut each secondary slot to one erase sector ([D174]); the `br_image_off
0x68000` in the IAR row is the old secure slot offset, which dates it.

**The path cannot run on the current layout.** A `0x7E00` secondary cannot hold a `0x87A00`
image, so `ra8m2_TFM_update_iar` refuses to flash — correctly, since the secondary images
`scripts/sign_secondary.py` would produce have nowhere to go. It becomes testable again when the
non-secure slots move to OSPI and the secondaries can be restored to full size.

| Run | Date | Result | Entry |
|---|---|---|---|
| `ra8m2_TFM_update_gcc` | 2026-10-08 | both images install from their secondary slots; a second reset reports `Swap type: none`, so the secondary is erased and there is no re-install | [D100] |
| `ra8m2_TFM_update_iar` | 2026-10-09 | install confirmed from `rsp.br_hdr`: `ih_ver` 2.3.0 at `br_image_off 0x68000`, which the launch had flashed at 2.2.0 | [D106] |

The IAR run confirms the install only; the erase on second boot was shown under GCC. RA6M5 has no
upgrade launch.

Image-0 slot order is reversed on RA8M2 ([RA8M2_SOLUTION.md](RA8M2_SOLUTION.md)).

---

## 5. Measured boot

A passing attestation suite does not prove measured boot (it passes with no software components),
so each result below was read from the boot record.

| Part and toolchain | Date | Result | Entry |
|---|---|---|---|
| RA6M5 | 2026-10-02 | confirmed from the boot record | [D081] |
| RA8M2 GCC | 2026-10-06 | decoded from the record at `0x22000000`; [D095] had assumed it | [D096] |
| RA8M2 IAR | 2026-10-09 | decoded, both measurements matching the signed images' SHA-256 TLVs | [D105] |

---

## 6. RA6E1

Reference only and not re-run against the current build (README). Its last results — all 13
secure services and 5/5 non-secure regression suites — predate the isolation-HAL move.

---

## 7. Results without a full capture

Secure half partial: RA8M2 GNU L3. No log entry behind the figure: RA8M2 GCC PSA Arch
attestation 1/0/0.

The three RA6M5 entries that stood here are closed. GNU L1+IPC, GNU L2 and IAR L2 all have both
halves captured ([D173]).

## 8. A defect no suite reaches

The FSP 6.7 `mbedtls_aes_crypt_ctr()` partial-block defect:
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) §2.

---

## 9. Suites that have never run

Gaps in coverage, not known failures.

| Suite | Option | Why it has not run | Worth running? |
|---|---|---|---|
| Firmware Update | `TEST_S_FWU`, `TEST_NS_FWU` | `TFM_PARTITION_FIRMWARE_UPDATE` is OFF | It exercises the PSA Firmware Update API over the MCUboot slots, and the bootloader half was proven on RA8M2 before the repartition. Blocked for now: RA8M2's secondaries are one sector and cannot hold an image (§4). Whether the partition fits is a region question ([CONFIGURATION.md](CONFIGURATION.md) §6) |
| SLIH above isolation 1 | `CONFIG_TFM_SLIH_API` | No SLIH tree or launch exists above isolation 1, and none at all on RA8M2. The SLIH service declares the same MMIO region as FLIH, and that path has never been exercised above isolation 1 | Yes, once the trees and launches are made |
| PSA Arch Firmware Framework | `TEST_PSA_API=IPC` | Only the crypto, attestation and storage suites have been built | Yes. It is a different test body from the developer-API suites already run |
| FPU | `TEST_S_FPU`, `TEST_NS_FPU` | `CONFIG_TFM_ENABLE_CP10CP11` is OFF and the port is soft-float throughout | Only if floating point is enabled. RA8M2 is a Cortex-M85 with FP hardware, so this is a real gap for that part |
| Non-secure client ID management | `TEST_NS_MANAGE_NSID` | `TFM_NS_MANAGE_NSID` is not set | Yes, and cheap |
| QCBOR and t_cose self-tests | `TEST_NS_QCBOR`, `TEST_NS_T_COSE` | never enabled | Yes, and cheap. Both libraries already ship, linked for attestation |
| Multi-core | `TEST_NS_MULTI_CORE` | `TFM_MULTI_CORE_TOPOLOGY` is OFF and the second core is unused | Not applicable while the port is single-core |

Covered: PS, ITS, crypto, attestation, platform, SFN, FLIH on both parts and toolchains, and the
three PSA Arch suites. Not a suite but a gap: the shipped default, which §1 covers.
