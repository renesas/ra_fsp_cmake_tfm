#!/usr/bin/env python3
"""Flash one e2 launch configuration and capture its RTT logs, headless.

The launch file is the single source of truth: it carries the target device, the probe
speed, every image with its load flag and load address, and nothing else needs to agree
with it. Read it rather than restating any of that here.

RTT control-block addresses are NOT stored anywhere - they are read from the .axf at run
time with arm-none-eabi-nm. They move on every relink and differ between toolchains, and a
stale address presents as a dead console rather than an error (DECISIONS D070), so this
tool refuses to use a cached one.

Each image has its own control block and a viewer sees only the block it is attached to
(DECISIONS D025), so a regression run needs two captures: the secure suites on tfm_s's
block, the non-secure suites on tfm_ns's.

Usage:
    python hw_run.py <launch-name> [--capture BLOCK] [--seconds N] [--dry-run]
    python hw_run.py ra6m5_TFM_flih_gcc --dry-run      report, touch no hardware
    python hw_run.py ra6m5_TFM_flih_gcc                both blocks, a cycle each
    python hw_run.py --parse <logfile>                 parse a captured log only
"""

import argparse
import os
import re
import subprocess
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E2_DEBUG = os.path.join(REPO_ROOT, "e2_debug")
DEFAULT_JLINK = r"C:\Program Files\SEGGER\JLink_V940"
DEFAULT_NM = (r"C:\Program Files (x86)\Arm GNU Toolchain arm-none-eabi"
              r"\13.2 Rel1\bin\arm-none-eabi-nm.exe")
# The flash session holds the core halted for this long after programming, so the capture
# can attach before anything runs. Only the part of it the logger does not need is dead time.
HOLD_MS = 20000
# Ceilings for the two markers the run waits on, in seconds.
FLASH_TIMEOUT = 300
ATTACH_TIMEOUT = 60
# The probe link drops occasionally: a session has been seen to report a DAP failure
# mid-erase, and a capture to attach cleanly and then read nothing. Neither is a result, so
# a cycle that produces one is run again rather than reported.
ATTEMPTS = 3
# J-Link needs a moment to release the probe between a terminated logger and the next
# session; back-to-back cycles are where the link has failed.
SETTLE_SECONDS = 3

# RA8 parts answer MRAM at two aliases a fixed distance apart (BSP_FEATURE_TZ_NS_OFFSET), and
# which one reaches a given byte is decided by the RDPM boundary rather than by the address
# (DECISIONS D073). A launch that loads an image at or above this delta is on such a part.
MRAM_NS_OFFSET = 0x10000000
MRAM_SECURE_BASE = 0x02000000
# R_PSCU_BASE + CFSAMONA, from R7KA8M2JF_core0.h. CFS2 holds the offset at which non-secure
# MRAM starts. With no partition programmed the field reads saturated, i.e. a device whose
# non-secure region begins past the end of the array.
CFSAMONA_ADDR = 0x40204030
CFSAMONA_CFS2_MSK = 0x00FF8000

# A flash session that prints any of these did not program the part, whatever it exits with.
# The link failures were seen on this bench. `Verification failed` and `Timeout while erasing
# sectors` were recorded verbatim from an unprovisioned part (DECISIONS D175). `Error while
# programming` has not been seen here and is matched because it can mean nothing else.
_FLASH_ERROR_RE = re.compile(
    r"Failed to erase|Failed to configure AP|Failed to initialize DAP|"
    r"Communication timed out|Could not (?:connect|halt)|Cannot connect|"
    r"Verification failed|Timeout while erasing sectors|Error while programming")

# Commander echoes every command it runs, so each download's outcome sits between its own
# `Downloading file [` line and the next prompt.
_DOWNLOAD_RE = re.compile(r"Downloading file \[.*?(?=J-Link>|\Z)", re.S)
_DOWNLOAD_OK_RE = re.compile(r"^O\.K\.\s*$", re.M)
_ERASE_DONE_RE = re.compile(r"Erasing done\.")

# A loadable image line in the launch file:
#   <path>|<load>|<?>|<symbols>|<offset>|...
_IMAGE_RE = re.compile(
    r'<listEntry value="'
    r'(?P<path>[A-Za-z]:\\[^"|]*?\.(?:elf|axf|bin|hex|srec))\|'
    r'(?P<load>true|false)\|'
    r'(?P<f2>true|false)\|'
    r'(?P<symbols>true|false)\|'
    r'(?P<offset>[0-9A-Fa-f]*)\|')


class LaunchError(Exception):
    pass


def read_launch(name):
    """Return dict with device, speed and the image list from a .launch file."""
    path = os.path.join(E2_DEBUG, name if name.endswith(".launch") else name + ".launch")
    if not os.path.exists(path):
        raise LaunchError("no such launch: %s" % path)
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()

    def attr(key):
        m = re.search(r'%s"\s+value="([^"]*)"' % re.escape(key), text)
        return m.group(1) if m else None

    device = attr("targetDevice")
    if not device:
        raise LaunchError("%s: no targetDevice" % path)
    # A launch holds one speed per probe type. Name the J-Link key in full: matching a bare
    # "speed" takes whichever comes first in the file, and on RA8M2 that is the E2 Lite's
    # "auto", which J-Link Commander would read as its own adaptive clocking.
    speed = attr("com.renesas.hardwaredebug.arm.jlink.interface.speed") or "4000"

    # setTZBoundaries must be false on every probe a launch names
    # (E2_PROJECT_REQUIREMENTS.md section 6). Refuse to flash otherwise.
    if re.search(r'setTZBoundaries[^/]*value="true"', text):
        raise LaunchError("%s: setTZBoundaries is true - refusing to flash" % path)

    # The launch's primary image (the Main tab's "Image file name") is NOT in the
    # additional-images list. The RA6M5 launches happen to repeat bl2.elf in that list and
    # the RA8M2 launches do not, so a tool that reads only the list erases bl2 and never
    # reprograms it on RA8M2. Take the primary first, then drop any repeat of it.
    images = []
    primary = attr("org.eclipse.cdt.debug.gdbjtag.core.imageFileName")
    if primary:
        images.append({
            "path": primary,
            "load": attr("org.eclipse.cdt.debug.gdbjtag.core.loadImage") == "true",
            "symbols": True,
            "offset": attr("org.eclipse.cdt.debug.gdbjtag.core.imageOffset") or "0",
        })
    for m in _IMAGE_RE.finditer(text):
        images.append({
            "path": m.group("path"),
            "load": m.group("load") == "true",
            "symbols": m.group("symbols") == "true",
            "offset": m.group("offset") or "0",
        })
    seen = set()
    unique = []
    for img in images:
        key = img["path"].lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(img)
    images = unique
    if not images:
        raise LaunchError("%s: no image entries found" % path)
    return {"name": name, "path": path, "device": device,
            "speed": speed, "images": images}


def rtt_address(axf, nm=DEFAULT_NM):
    """Read the _SEGGER_RTT control-block address out of an image. None if absent."""
    if not os.path.exists(axf):
        return None
    try:
        out = subprocess.run([nm, axf], capture_output=True, text=True, timeout=120).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == "_SEGGER_RTT":
            return "0x" + parts[0].upper()
    return None


def launch_ns_boundary(launch):
    """The MRAM offset at which non-secure starts, as this launch's load addresses imply it.

    None on a part with one alias, where there is no boundary for an erase to respect.
    """
    ns = [int(img["offset"], 16) for img in launch["images"]
          if img["load"] and img["offset"] and int(img["offset"], 16) >= MRAM_NS_OFFSET]
    if not ns:
        return None
    return min(ns) - MRAM_NS_OFFSET - MRAM_SECURE_BASE


def provisioned_ns_boundary(launch, jlink_dir, out_dir):
    """The MRAM offset at which non-secure starts, read out of the device.

    The boundary is whatever RDPM programmed, never a family constant and never a build-time
    value. A device partitioned to a different profile than the images were built for picks
    the wrong alias for every access, and nothing in the build can see it (DECISIONS D074,
    D076), so it is read here - the way the RTT addresses are read from the .axf rather than
    cached. The session halts the core and reads one register; it programs nothing.
    """
    cmd_path = os.path.join(out_dir, "cfsamona.jlink")
    log_path = os.path.join(out_dir, "cfsamona.txt")
    with open(cmd_path, "w", encoding="utf-8") as fh:
        fh.write("device %s\nsi SWD\nspeed %s\nconnect\nhalt\nmem32 0x%08X, 1\nexit\n"
                 % (launch["device"], launch["speed"], CFSAMONA_ADDR))
    with open(log_path, "w", encoding="utf-8") as out:
        try:
            subprocess.run([os.path.join(jlink_dir, "JLink.exe"), "-CommandFile", cmd_path],
                           stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                           timeout=FLASH_TIMEOUT)
        except subprocess.SubprocessError as exc:
            raise LaunchError("reading CFSAMONA failed: %s; see %s" % (exc, log_path))
    with open(log_path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    m = re.search(r"%s\s*=\s*([0-9A-Fa-f]{8})" % ("%08X" % CFSAMONA_ADDR), text)
    if not m:
        raise LaunchError("could not read CFSAMONA; see %s" % log_path)
    raw = int(m.group(1), 16)
    if (raw & CFSAMONA_CFS2_MSK) == CFSAMONA_CFS2_MSK:
        raise LaunchError(
            "CFSAMONA reads 0x%08X: the TrustZone partition is not programmed, so the whole "
            "of MRAM is secure and the non-secure alias has nothing behind it. Flashing would "
            "stall erasing it and the secure image would fault handing off to non-secure. "
            "Program the boundaries with RDPM (RA8M2_SOLUTION.md) first." % raw)
    return raw & CFSAMONA_CFS2_MSK


def program_entries(launch):
    """The images that actually reach flash, as (address, path) in load order.

    address is None where the image carries its own. bl2 is flashed as .elf, because a raw
    .bin has no section boundaries and a loader that fills the gaps writes the
    option-setting words (DESIGN.md 8.4) - two boards were lost that way. A .bin here is a
    signed MCUboot slot image, placed at the explicit offset the launch file gives, which
    never spans those words.

    An .axf entry supplies symbols, not an image: tfm_s and tfm_ns reach flash as their
    SIGNED .bin at the slot offset. Programming the .axf would overwrite that slot with the
    unsigned image, which BL2 then refuses.

    The dry run reports this list, so what it shows is what gets programmed.
    """
    out = []
    for img in launch["images"]:
        if not img["load"]:
            continue
        name = os.path.basename(img["path"]).lower()
        if name.endswith(".axf"):
            continue
        if name.endswith(".bin"):
            if name.startswith("bl2"):
                raise LaunchError("refusing to flash %s - flash bl2.elf/.hex/.srec, "
                                  "never bl2.bin" % name)
            out.append(("0x" + (img["offset"].lstrip("0") or "0"), img["path"]))
        else:
            # An .elf/.hex/.srec carries its own addresses, so the launch offset is unused.
            # A non-zero one would relocate the image, which this tool does not do: stop
            # rather than program it at the wrong place.
            if img["offset"].strip("0 ") and int(img["offset"], 16):
                raise LaunchError("%s has load offset 0x%s - relocation is not supported"
                                  % (name, img["offset"]))
            out.append((None, img["path"]))
    if not out:
        raise LaunchError("%s: no loadable image - nothing to flash" % launch["path"])
    # Everything below would be found out only after the erase has already run, so check it
    # here, while the part is still intact.
    missing = [p for _, p in out if not os.path.exists(p)]
    if missing:
        raise LaunchError("%s: image not built: %s" % (launch["path"], ", ".join(missing)))
    # A complete TF-M flash is BL2 plus at least one signed slot. A launch that names only
    # a bootloader is a debug-attach configuration or a stale leftover, and programming it
    # after the erase leaves the part with no application.
    if not any(os.path.basename(p).lower().startswith("bl2") for _, p in out):
        raise LaunchError("%s: no bl2 image in the load list - the erase would leave the "
                          "part without a bootloader" % launch["path"])
    if not any(p.lower().endswith(".bin") for _, p in out):
        raise LaunchError("%s: bootloader only, no signed slot image - refusing to erase"
                          % launch["path"])
    return out


def flash_commands(launch, rtt_addrs=(), erase_limit=None):
    """J-Link Commander command file that erases and programs the loadable images.

    erase_limit is the last secure-alias address the erase may touch, or None for a chip
    erase. J-Link registers one bank across the whole array at the secure alias, so on a
    partitioned part a chip erase walks addresses that answer only on the non-secure alias
    and spends about 33 seconds per 32 KB sector failing to erase each one - at most ten of
    them on RA8M2's 1 MB MRAM, which reads as a hang rather than an error. Erasing only as
    far as the boundary still covers BL2, the ITS/PS backing region, the secure slots and
    the NSC, and each loadfile then erases the sectors it programs.

    What this does NOT erase is the non-secure secondary slot: J-Link reports no bank within
    any range given at the non-secure alias, so `erase` cannot reach it and nothing is loaded
    there to erase it in passing. A run therefore inherits whatever the previous one left in
    that slot.
    """
    lines = ["device %s" % launch["device"], "si SWD",
             "speed %s" % launch["speed"], "connect", "halt",
             "erase" if erase_limit is None
             else "erase 0x%08X 0x%08X" % (MRAM_SECURE_BASE, erase_limit)]
    for addr, img_path in program_entries(launch):
        lines.append("loadfile %s" % img_path if addr is None
                     else "loadfile %s,%s" % (img_path, addr))
    # No g here on purpose. r leaves the core at the reset vector, so the capture can be
    # attached before any output exists. Starting the core here instead costs the whole
    # boot log: JLinkRTTLogger sets RdOff to WrOff when it attaches, discarding whatever is
    # already buffered, so output printed before it attaches cannot be recovered.
    lines.append("r")
    # The control block is ordinary RAM and a warm reset does not clear it. SEGGER_RTT's
    # init skips re-initialisation whenever the "SEGGER RTT" ID is still present, which it
    # is, so WrOff and RdOff survive and the next capture opens with the previous boot's
    # output. One run's log was two identical halves because of this. Zero the first
    # up-buffer's offsets here, while the core is halted and before anything can attach, so
    # every byte captured belongs to the boot that follows.
    for addr in rtt_addrs:
        base = int(addr, 16)
        lines.append("w4 0x%08X, 0" % (base + 0x24))   # aUp[0].WrOff
        lines.append("w4 0x%08X, 0" % (base + 0x28))   # aUp[0].RdOff
    # Hold the session open with the core still halted. The capture is started while this
    # sleep runs, and g then releases the core with the capture already attached. Leaving
    # it to exit would start the core too - a J-Link session releases the core when it
    # closes, which was measured - but at a moment nothing can observe or wait for, and
    # captures were intermittently empty because of it.
    lines.append("sleep %d" % HOLD_MS)
    lines.append("g")
    lines.append("exit")
    return "\n".join(lines) + "\n"


def capture_targets(launch):
    """The (label, axf, rtt-address) triples a run needs, in print order."""
    out = []
    for img in launch["images"]:
        base = os.path.basename(img["path"]).lower()
        if not base.endswith(".axf"):
            continue
        label = "tfm_s" if base.startswith("tfm_s") else (
            "tfm_ns" if base.startswith("tfm_ns") else base[:-4])
        out.append((label, img["path"], rtt_address(img["path"])))
    order = {"tfm_s": 0, "tfm_ns": 1}
    out.sort(key=lambda t: order.get(t[0], 9))
    return out


def flash_session_ok(text):
    """Whether a session's own output says it erased and programmed the part.

    Its exit code does not say. A session that failed every download still exits 0
    (DECISIONS D175), which is why this reads the output instead.

    Two checks, because neither covers the other's blind spot. First, every download is
    acknowledged: Commander prints a bare O.K. line after each one that succeeded, so a
    download block without that line did not program. Counting those lines over the whole
    session will not do - a USB resync warning splits `Connecting to J-Link via USB...O.K.`
    and leaves an O.K. of its own before the first download. Second, no known failure
    string, because a failure can still print its acknowledgement and an erase failure
    happens before any download at all.

    `Timeout while calculating CRC` is deliberately not one of those strings. It is a failed
    fast compare, which falls back to a full read-back that can pass. Twelve of them preceded
    the failure in D175, but `Verification failed` is what records the outcome.

    A session that never reaches its hold is not this function's case. _wait_for catches that
    one and the run stops there, which is what happened to the chip erase D175 measured.

    Returns (ok, reason), where reason is empty when ok.
    """
    if not _ERASE_DONE_RE.search(text):
        return False, "the erase did not report completion"
    downloads = _DOWNLOAD_RE.findall(text)
    if not downloads:
        return False, "no image was downloaded"
    silent = sum(1 for d in downloads if not _DOWNLOAD_OK_RE.search(d))
    if silent:
        return False, ("%d of %d downloads were not acknowledged"
                       % (silent, len(downloads)))
    hit = _FLASH_ERROR_RE.search(text)
    if hit:
        return False, "the session reported %s" % hit.group(0)
    return True, ""


def _wait_for(path, marker, timeout):
    """True once marker appears in the file at path, False if timeout passes first."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                if marker in fh.read():
                    return True
        except OSError:
            pass
        time.sleep(0.25)
    return False


def run_cycle(launch, block, addr, out_dir, seconds, jlink_dir, cmd_path):
    """Flash, start the capture, release the core, and drain one RTT block to a log.

    The ordering is the whole point. The flash session programs the part, resets to the
    halted vector, clears the control block's offsets and then sleeps, still holding the
    core. The capture attaches during that sleep, so it is reading before the first byte
    exists. The session's own g then releases the core.

    Two J-Link sessions can hold one probe at once, which is what allows the logger to
    attach while the flash session is still open.

    JLinkRTTLogger streams until it is killed, so the drain is a fixed wait. It also
    prompts before overwriting, which would hang unattended: remove the file first.

    Returns (log_path, flash_ok, reason). The log is absent when the capture never
    attached, which is a result the caller handles rather than an error.
    """
    log_path = os.path.join(out_dir, block + ".log")
    diag_path = log_path + ".jlink.txt"
    flash_path = os.path.join(out_dir, block + ".flash.txt")
    if os.path.exists(log_path):
        os.remove(log_path)

    exe = os.path.join(jlink_dir, "JLinkRTTLogger.exe")
    # -RTTChannel 0 is not optional. JLinkRTTLogger defaults to channel 1, which in these
    # images is an allocated but unused buffer of size 0, so it attaches successfully,
    # reports no error, and logs nothing at all.
    logger_cmd = [exe, "-Device", launch["device"], "-If", "SWD", "-Speed", launch["speed"],
                  "-RTTAddress", addr, "-RTTChannel", "0", log_path]

    with open(flash_path, "w", encoding="utf-8") as flash_out:
        jlink = subprocess.Popen(
            [os.path.join(jlink_dir, "JLink.exe"), "-CommandFile", cmd_path],
            stdin=subprocess.DEVNULL, stdout=flash_out, stderr=subprocess.STDOUT)
        # Commander echoes each command it runs, so this marks the moment programming
        # finished and the core is sitting halted.
        if not _wait_for(flash_path, "J-Link>sleep", FLASH_TIMEOUT):
            jlink.kill()
            raise LaunchError("flashing did not reach its hold; see %s" % flash_path)

        # Keep the logger's own output. It reports which channel it selected and its size,
        # and a silent failure here is indistinguishable from a target that printed nothing.
        with open(diag_path, "w", encoding="utf-8") as diag:
            logger = subprocess.Popen(logger_cmd, stdin=subprocess.DEVNULL,
                                      stdout=diag, stderr=subprocess.STDOUT)
            attached = _wait_for(diag_path, "Getting RTT data from target", ATTACH_TIMEOUT)
            if not attached:
                print("hw_run: capture did not attach within %ds; see %s"
                      % (ATTACH_TIMEOUT, diag_path), file=sys.stderr)
            try:
                jlink.wait(timeout=FLASH_TIMEOUT)
            except subprocess.TimeoutExpired:
                jlink.kill()
            try:
                logger.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                logger.terminate()
                try:
                    logger.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    logger.kill()
    with open(flash_path, encoding="utf-8", errors="replace") as fh:
        flash_ok, flash_why = flash_session_ok(fh.read())
    time.sleep(SETTLE_SECONDS)
    return log_path, flash_ok, flash_why


_SUITE_RESULT_RE = re.compile(r"Test suite '(?P<name>.+?)' has.*?(?P<verdict>PASSED|FAILED)")
_TEST_FAIL_RE = re.compile(r"TEST:\s+(\S+)\s+-\s+FAILED")
_PSA_REPORT_RE = re.compile(r"\*{3,}\s*(?P<name>[^*]+?)\s*Suite Report\s*\*{3,}")
_PSA_TOTAL_RE = re.compile(r"TOTAL (?P<key>[A-Z ]+?)\s*:\s*(?P<n>\d+)")
_SMOKE_FAIL_RE = re.compile(r"^\[NS\]\s+(\d+\..*?)\s+\.\.\.\s+(?!ok)(\S+)", re.M)


def _blank():
    return {"tfm_version": None, "isolation": None, "suites": [], "suites_passed": 0,
            "suites_failed": 0, "failed_cases": [], "dummy_keys": False,
            "skipped_p384": False, "verify_only_ecdsa": False, "started": False,
            "completed": False, "expected_tests": False, "format": "unknown",
            "psa_totals": None}


def parse_log(text):
    """Pull verdicts out of a captured RTT log, whichever suite produced it.

    Three applications print to these consoles and none of them share a format: tf-m-tests,
    the PSA Arch suites, and the secure-service smoke test. A log is matched on the banner
    its application prints, not on the launch name, because a launch is free to pair any
    secure image with any non-secure one.
    """
    # The console interleaves NUL bytes between writes and the suites colour their output;
    # neither belongs to the text being matched.
    clean = re.sub(r"\x1b?\[[0-9;]*m", "", text).replace("\x00", "")
    out = _blank()
    banner = re.search(r"Booting TF-M (\S+)", clean)
    isolation = re.search(r"TF-M isolation level is:\s*(\S+)", clean)
    out["tfm_version"] = banner.group(1) if banner else None
    out["isolation"] = isolation.group(1).strip() if isolation else None
    out["dummy_keys"] = "dummy keys" in clean
    # A suite that self-skips still reports PASSED; these two are known and are not
    # evidence the algorithm works (TEST_RESULTS.md section 1).
    out["skipped_p384"] = "P384 is unsupported" in clean
    out["verify_only_ecdsa"] = "NOT SUPPORTED by the implementation for signing" in clean

    if "PSA Architecture Test Suite" in clean:
        out["format"] = "psa-arch"
        out["started"] = True
        out["expected_tests"] = True
        totals = dict((m.group("key").strip(), int(m.group("n")))
                      for m in _PSA_TOTAL_RE.finditer(clean))
        name = _PSA_REPORT_RE.search(clean)
        if name and totals:
            out["psa_totals"] = totals
            out["completed"] = True
            failed = totals.get("FAILED", 0) + totals.get("SIM ERROR", 0)
            out["suites"] = [(("%s (%d of %d passed, %d skipped)"
                               % (name.group("name").strip(),
                                  totals.get("PASSED", 0), totals.get("TESTS", 0),
                                  totals.get("SKIPPED", 0))),
                              "FAILED" if failed else "PASSED")]
            out["suites_passed"] = 0 if failed else 1
            out["suites_failed"] = 1 if failed else 0
        return out

    if "secure service smoke test" in clean:
        out["format"] = "smoke"
        out["started"] = True
        out["expected_tests"] = True
        passed = "==== ALL PASSED ====" in clean
        failures = [m.group(1) for m in _SMOKE_FAIL_RE.finditer(clean)]
        out["completed"] = passed or bool(failures)
        if out["completed"]:
            out["suites"] = [("secure service smoke test",
                              "FAILED" if failures else "PASSED")]
            out["suites_passed"] = 0 if failures else 1
            out["suites_failed"] = 1 if failures else 0
            out["failed_cases"] = failures
        return out

    out["format"] = "tf-m-tests"
    out["suites"] = [(m.group("name"), m.group("verdict"))
                     for m in _SUITE_RESULT_RE.finditer(clean)]
    out["failed_cases"] = _TEST_FAIL_RE.findall(clean)
    out["suites_passed"] = sum(1 for _, v in out["suites"] if v == "PASSED")
    out["suites_failed"] = sum(1 for _, v in out["suites"] if v == "FAILED")
    # The start marker differs by block: "Booting TF-M" is printed by the secure image into
    # the secure block, so a non-secure capture never carries it.
    out["started"] = bool(banner) or "Non-Secure system starting" in clean
    out["completed"] = ("End of Secure test suites" in clean
                        or "End of Non-secure test suites" in clean)
    # Only a build that announces the header is expected to produce suites. The secure half
    # of a PSA Arch run boots, prints its MPU layout and runs nothing, which is correct and
    # must not read as a lost capture.
    out["expected_tests"] = "Execute test suites" in clean
    return out


def verdict(parsed):
    if parsed["suites_failed"] or parsed["failed_cases"]:
        return "FAIL"
    if parsed["suites"]:
        return "PASS" if (parsed["started"] and parsed["completed"]) else "PARTIAL"
    if parsed["started"] and not parsed["expected_tests"]:
        return "NO TESTS"
    return "NO RESULT"


def report(parsed):
    v = verdict(parsed)
    print("verdict        : %s" % v)
    print("format         : %s" % parsed["format"])
    print("tfm            : %s" % parsed["tfm_version"])
    print("isolation      : %s" % parsed["isolation"])
    print("suites         : %d passed, %d failed"
          % (parsed["suites_passed"], parsed["suites_failed"]))
    for name, sv in parsed["suites"]:
        print("    %-6s %s" % (sv, name))
    if parsed["failed_cases"]:
        print("failed cases   : %s" % ", ".join(parsed["failed_cases"]))
    if v == "NO TESTS":
        print("note           : booted, and this build runs no tests on this block")
    if parsed["suites"] and not parsed["started"]:
        print("note           : no start marker - the capture attached after the run had "
              "begun, and the opening output is not recoverable")
    if parsed["expected_tests"] and not parsed["completed"]:
        print("note           : no end-of-run marker - the capture stopped before the run "
              "finished; raise --seconds")
    if parsed["skipped_p384"]:
        print("note           : P-384 self-skipped; reported PASSED without testing")
    if parsed["verify_only_ecdsa"]:
        print("note           : deterministic ECDSA ran verification only")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("launch", nargs="?", help="launch name, e.g. ra6m5_TFM_flih_gcc")
    ap.add_argument("--jlink-dir", default=DEFAULT_JLINK)
    ap.add_argument("--nm", default=DEFAULT_NM)
    ap.add_argument("--out", default=None, help="directory for the command file and logs")
    ap.add_argument("--dry-run", action="store_true",
                    help="write the command file and report addresses; touch no hardware")
    ap.add_argument("--capture", choices=("both", "tfm_s", "tfm_ns", "none"),
                    default="both",
                    help="which RTT blocks to capture, one full cycle each "
                         "(default both)")
    ap.add_argument("--seconds", type=int, default=60,
                    help="how long to drain with --capture (default 60)")
    ap.add_argument("--parse", metavar="LOGFILE", help="parse a captured log and exit")
    args = ap.parse_args()

    if args.parse:
        with open(args.parse, encoding="utf-8", errors="replace") as fh:
            parsed = parse_log(fh.read())
        report(parsed)
        return 0 if verdict(parsed) in ("PASS", "NO TESTS") else 1

    if not args.launch:
        ap.error("a launch name is required unless --parse is given")

    launch = read_launch(args.launch)
    targets = capture_targets(launch)
    # Reject a missing or unsafe image before the probe is touched at all, not just before
    # the erase: the boundary read below halts the core.
    program_entries(launch)
    out_dir = args.out or os.path.join(os.path.expanduser("~"), ".hw_run", launch["name"])
    os.makedirs(out_dir, exist_ok=True)

    # The launch says where non-secure begins; CFSAMONA says where it actually begins on this
    # device. A dry run has only the first, which is why it reports its source.
    intended = launch_ns_boundary(launch)
    boundary = intended
    if intended is not None and not args.dry_run:
        boundary = provisioned_ns_boundary(launch, args.jlink_dir, out_dir)
        if boundary != intended:
            raise LaunchError(
                "CFSAMONA puts non-secure MRAM at 0x%X, but this launch loads its non-secure "
                "image as though it began at 0x%X. The device is partitioned to a different "
                "profile than these images were built for; every access would pick the wrong "
                "alias." % (boundary, intended))
    erase_limit = None if boundary is None else MRAM_SECURE_BASE + boundary - 1

    # Build the command text before creating the file: a refused launch must not leave an
    # empty flash.jlink behind for someone to find and run.
    commands = flash_commands(launch, [a for _, _, a in targets if a], erase_limit)

    cmd_path = os.path.join(out_dir, "flash.jlink")
    with open(cmd_path, "w", encoding="utf-8") as fh:
        fh.write(commands)

    print("launch   : %s" % launch["path"])
    print("device   : %s @ %s kHz" % (launch["device"], launch["speed"]))
    if boundary is not None:
        print("boundary : non-secure MRAM at 0x%X, %s; erasing to 0x%08X"
              % (boundary, "read from CFSAMONA" if not args.dry_run
                 else "as the launch implies it - not read, this is a dry run", erase_limit))
    print("flash    : %s" % cmd_path)
    for addr, img_path in program_entries(launch):
        print("    program %-10s %s" % (addr or "(own)", img_path))
    print("rtt      :")
    for label, axf, addr in targets:
        print("    %-7s %-12s %s" % (label, addr or "NOT FOUND", axf))

    # One block per cycle: JLinkRTTLogger takes a single -RTTAddress, and each image has
    # its own control block (DECISIONS D025). Each cycle re-erases and reprograms, so both
    # logs are a first boot with ITS, PS and the NV counters at their provisioned values -
    # a second capture on an already-provisioned part would exercise a different path.
    blocks = {"both": ["tfm_s", "tfm_ns"], "none": []}.get(args.capture, [args.capture])
    addrs = dict((lbl, a) for lbl, _, a in targets)
    if blocks:
        print("capture  : %s, %ds each, one erase-program-run cycle per block"
              % (", ".join("%s %s" % (b, addrs.get(b) or "NO ADDRESS") for b in blocks),
                 args.seconds))

    if args.dry_run:
        return 0

    jlink = os.path.join(args.jlink_dir, "JLink.exe")
    if not blocks:
        rc = subprocess.run([jlink, "-CommandFile", cmd_path]).returncode
        print("JLink.exe exit %d" % rc)
        return rc

    missing = [b for b in blocks if not addrs.get(b)]
    if missing:
        print("hw_run: no RTT address for %s - run --dry-run to see why"
              % ", ".join(missing), file=sys.stderr)
        return 2

    verdicts = []
    for n, block in enumerate(blocks, 1):
        print("\n=== cycle %d of %d: %s  rtt %s" % (n, len(blocks), block, addrs[block]))
        for attempt in range(1, ATTEMPTS + 1):
            log_path, flash_ok, flash_why = run_cycle(
                launch, block, addrs[block], out_dir, args.seconds, args.jlink_dir, cmd_path)
            # JLinkRTTLogger creates the log only once it has attached, so a logger that
            # never attached leaves none behind. That is the no-capture case the retry
            # below exists for, so it is read as the empty capture it is.
            captured = ""
            if os.path.exists(log_path):
                with open(log_path, encoding="utf-8", errors="replace") as fh:
                    captured = fh.read()
            parsed = parse_log(captured)
            v = verdict(parsed)
            # A real test failure is a result and is reported as it stands. Only a cycle
            # that produced no usable capture, or one whose flashing failed, is repeated.
            if flash_ok and v in ("PASS", "FAIL", "NO TESTS"):
                break
            if attempt < ATTEMPTS:
                why = ("flash failed, %s" % flash_why) if not flash_ok else v
                print("   %s: %s, retrying (%d of %d)"
                      % (block, why, attempt + 1, ATTEMPTS))
        if not flash_ok:
            print("   %s: flashing failed on every attempt, %s; see %s"
                  % (block, flash_why, os.path.join(out_dir, block + ".flash.txt")),
                  file=sys.stderr)
        report(parsed)
        verdicts.append(verdict(parsed))
    print("\noverall  : %s" % ", ".join("%s %s" % (b, v)
                                        for b, v in zip(blocks, verdicts)))
    # NO TESTS is a correct outcome for a block a build does not exercise, so it does not
    # sink the run - but a run where no block ran anything is not a pass.
    ok = (all(v in ("PASS", "NO TESTS") for v in verdicts)
          and any(v == "PASS" for v in verdicts))
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except LaunchError as exc:
        print("hw_run: %s" % exc, file=sys.stderr)
        sys.exit(2)
