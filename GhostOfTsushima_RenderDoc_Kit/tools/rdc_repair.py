#!/usr/bin/env python3
"""
rdc_repair.py - Diagnose and repair D3D12 RenderDoc (.rdc) replay hangs.

Handles common single-threaded replay issues in heavy D3D12 captures (e.g.,
Ghost of Tsushima, Nixxes ports):
  1. Cross-queue Fence deadlocks (ID3D12CommandQueue::Wait ordered before
     matching Signal or referencing an uninitialized fence value).
  2. Individual ExecuteCommandLists submissions that hang/TDR the GPU during
     replay (DXGI_ERROR_DEVICE_HUNG / DXGI_ERROR_DEVICE_REMOVED).

Never modifies the original .rdc file. Always writes to a new output path.
Uses only Python standard library + renderdoccmd.exe.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Dict, List, Optional, Set, Tuple

CHUNK_RE = re.compile(r'name="([^"]+)"')
CHUNK_IDX_RE = re.compile(r'chunkIndex="(\d+)"')
RES_ID_RE = re.compile(r'<ResourceId name="([^"]+)"[^>]*>(\d+)</ResourceId>')
UINT_RE = re.compile(r'<uint name="([^"]+)"[^>]*>(\d+)</uint>')
ENUM_STR_RE = re.compile(r'<enum name="([^"]+)"[^>]*string="([^"]*)"')


def find_renderdoccmd(explicit: Optional[str] = None) -> str:
    if explicit:
        if os.path.isfile(explicit):
            return explicit
        raise FileNotFoundError(f"renderdoccmd.exe not found: {explicit}")

    script_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        r"C:\Program Files\RenderDoc\renderdoccmd.exe",
        os.path.normpath(
            os.path.join(script_dir, "..", "..", "TLOU2_RenderDoc_Kit", "RenderDoc_146_Test", "renderdoccmd.exe")
        ),
        shutil.which("renderdoccmd") or "",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    raise FileNotFoundError(
        "Could not locate renderdoccmd.exe. Pass --renderdoccmd <path>."
    )


def convert_rdc_to_zipxml(renderdoccmd: str, rdc_path: str, zipxml_path: str) -> None:
    print(f"[convert] Unpacking RDC -> zip.xml ...")
    t0 = time.time()
    proc = subprocess.run(
        [renderdoccmd, "convert", "-f", rdc_path, "-o", zipxml_path, "-c", "zip.xml"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"renderdoccmd convert (rdc->zip.xml) failed (exit {proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )
    print(f"[convert] Done in {time.time() - t0:.1f}s -> {zipxml_path}")


def convert_zipxml_to_rdc(renderdoccmd: str, zipxml_path: str, rdc_path: str) -> None:
    print(f"[convert] Repacking zip.xml -> {rdc_path} ...")
    t0 = time.time()
    proc = subprocess.run(
        [renderdoccmd, "convert", "-f", zipxml_path, "-o", rdc_path, "-c", "rdc"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"renderdoccmd convert (zip.xml->rdc) failed (exit {proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )
    print(f"[convert] Done in {time.time() - t0:.1f}s")


def test_replay(renderdoccmd: str, rdc_path: str, timeout: int) -> Tuple[bool, float, str]:
    """Run `renderdoccmd replay -l 1 <rdc>` with a timeout."""
    print(f"[replay] Testing {os.path.basename(rdc_path)} (timeout={timeout}s) ...")
    t0 = time.time()
    try:
        proc = subprocess.run(
            [renderdoccmd, "replay", "-l", "1", rdc_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        elapsed = time.time() - t0
        output = (proc.stdout + "\n" + proc.stderr).strip()
        ok = proc.returncode == 0
        status = "PASS" if ok else f"FAIL (exit {proc.returncode})"
        print(f"[replay] {status} in {elapsed:.1f}s")
        if not ok and output:
            for line in output.splitlines()[-5:]:
                print(f"         {line}")
        return ok, elapsed, output
    except subprocess.TimeoutExpired:
        elapsed = time.time() - t0
        print(f"[replay] TIMEOUT after {elapsed:.1f}s (treated as GPU hang)")
        return False, elapsed, f"TIMEOUT after {elapsed:.1f}s"


def analyze_zipxml(zipxml_path: str) -> Dict:
    queues: Dict[str, str] = {}
    fences_init: Dict[str, int] = {}
    fences_with_initial_contents: Set[str] = set()
    waits: List[Dict] = []
    signals: List[Dict] = []
    execs: List[Dict] = []
    total_chunks = 0

    in_chunk = False
    chunk_name = ""
    chunk_idx = -1
    buf: List[str] = []

    with open(zipxml_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if not in_chunk:
                if "<chunk " in line:
                    in_chunk = True
                    total_chunks += 1
                    m_name = CHUNK_RE.search(line)
                    m_idx = CHUNK_IDX_RE.search(line)
                    chunk_name = m_name.group(1) if m_name else ""
                    chunk_idx = int(m_idx.group(1)) if m_idx else -1
                    buf = [line]
            else:
                buf.append(line)
                if "</chunk>" in line:
                    if chunk_name in (
                        "ID3D12Device::CreateCommandQueue",
                        "ID3D12Device::CreateFence",
                        "Internal::Initial Contents",
                        "ID3D12CommandQueue::Wait",
                        "ID3D12CommandQueue::Signal",
                        "ID3D12CommandQueue::ExecuteCommandLists",
                    ):
                        txt = "".join(buf)
                        res_ids = dict(RES_ID_RE.findall(txt))
                        uints = dict(UINT_RE.findall(txt))
                        enums = dict(ENUM_STR_RE.findall(txt))

                        if chunk_name == "ID3D12Device::CreateCommandQueue":
                            qid = res_ids.get("pCommandQueue", "")
                            qtype = enums.get("Type", "UNKNOWN")
                            if qid:
                                queues[qid] = qtype
                        elif chunk_name == "ID3D12Device::CreateFence":
                            fid = res_ids.get("pFence", "")
                            init_val = int(uints.get("InitialValue", "0"))
                            if fid:
                                fences_init[fid] = init_val
                        elif chunk_name == "Internal::Initial Contents":
                            rid = res_ids.get("id", "")
                            if rid:
                                fences_with_initial_contents.add(rid)
                        elif chunk_name == "ID3D12CommandQueue::Wait":
                            waits.append(
                                {
                                    "chunkIndex": chunk_idx,
                                    "queue": res_ids.get("pQueue", ""),
                                    "fence": res_ids.get("pFence", ""),
                                    "value": int(uints.get("Value", "0")),
                                }
                            )
                        elif chunk_name == "ID3D12CommandQueue::Signal":
                            signals.append(
                                {
                                    "chunkIndex": chunk_idx,
                                    "queue": res_ids.get("pQueue", ""),
                                    "fence": res_ids.get("pFence", ""),
                                    "value": int(uints.get("Value", "0")),
                                }
                            )
                        elif chunk_name == "ID3D12CommandQueue::ExecuteCommandLists":
                            cmd_lists = re.findall(
                                r'<ResourceId typename="ID3D12CommandList \*"[^>]*>(\d+)</ResourceId>',
                                txt,
                            )
                            execs.append(
                                {
                                    "execNum": len(execs) + 1,
                                    "chunkIndex": chunk_idx,
                                    "queue": res_ids.get("pQueue", ""),
                                    "numLists": int(uints.get("NumCommandLists", str(len(cmd_lists)))),
                                    "cmdLists": cmd_lists,
                                }
                            )
                    in_chunk = False
                    buf = []

    # Detect deadlocking waits: Wait(fence, value) where fence's max value seen
    # so far (from InitialValue or earlier Signal) is < value, AND fence has no
    # Internal::Initial Contents chunk.
    deadlock_waits: List[Dict] = []
    events = []
    for w in waits:
        events.append(("wait", w["chunkIndex"], w))
    for s in signals:
        events.append(("signal", s["chunkIndex"], s))
    events.sort(key=lambda x: x[1])

    max_signaled: Dict[str, int] = dict(fences_init)
    for kind, _, item in events:
        fid = item["fence"]
        val = item["value"]
        if kind == "signal":
            if val > max_signaled.get(fid, -1):
                max_signaled[fid] = val
        else:
            seen = max_signaled.get(fid, 0)
            has_init = fid in fences_with_initial_contents
            if val > seen and not has_init:
                reason = "wait before signal"
                later_sigs = [
                    s for s in signals if s["fence"] == fid and s["value"] >= val and s["chunkIndex"] > item["chunkIndex"]
                ]
                if not later_sigs:
                    reason = "wait on uninitialized fence (no later signal)"
                entry = dict(item)
                entry["reason"] = reason
                entry["maxPriorValue"] = seen
                deadlock_waits.append(entry)

    return {
        "totalChunks": total_chunks,
        "queues": queues,
        "fencesInit": fences_init,
        "waits": waits,
        "signals": signals,
        "execs": execs,
        "deadlockWaits": deadlock_waits,
    }


def print_report(info: Dict) -> None:
    print("\n================ RDC D3D12 Diagnostics ================")
    print(f"Total chunks        : {info['totalChunks']}")
    print(f"Command queues      : {len(info['queues'])}")
    for qid, qtype in info["queues"].items():
        print(f"  - Queue {qid}: {qtype}")
    print(f"ExecuteCommandLists : {len(info['execs'])}")
    for ex in info["execs"]:
        qtype = info["queues"].get(ex["queue"], "UNKNOWN").replace("D3D12_COMMAND_LIST_TYPE_", "")
        lists_str = ", ".join(ex["cmdLists"][:6])
        if len(ex["cmdLists"]) > 6:
            lists_str += f", ... (+{len(ex['cmdLists']) - 6})"
        print(
            f"  #{ex['execNum']:2d}  chunkIndex={ex['chunkIndex']:6d}  "
            f"queue={ex['queue']}({qtype})  lists={ex['numLists']} [{lists_str}]"
        )
    print(f"Queue::Wait chunks  : {len(info['waits'])}")
    print(f"Queue::Signal chunks: {len(info['signals'])}")
    if info["deadlockWaits"]:
        print(f"\n[!] Detected {len(info['deadlockWaits'])} potentially deadlocking Wait chunk(s):")
        for w in info["deadlockWaits"]:
            print(
                f"  - chunkIndex={w['chunkIndex']}  queue={w['queue']}  "
                f"fence={w['fence']}  waitValue={w['value']}  (maxPrior={w['maxPriorValue']})  [{w['reason']}]"
            )
    else:
        print("\n[ok] No cross-queue fence Wait-before-Signal deadlocks detected.")
    print("=======================================================\n")


def patch_zipxml(
    xml_in: str,
    xml_out: str,
    skip_wait_chunk_indices: Set[int],
    skip_exec_nums: Set[int],
    keep_exec_max: Optional[int] = None,
) -> Tuple[int, int, int]:
    """Filter out specified Wait chunks and ExecuteCommandLists chunks, re-indexing chunkIndex."""
    removed_waits = 0
    removed_execs = 0
    exec_seen = 0
    new_idx = 0
    skip_chunk = False

    with open(xml_in, "r", encoding="utf-8", errors="replace") as fin, \
         open(xml_out, "w", encoding="utf-8", newline="") as fout:
        for line in fin:
            if "<chunk " in line:
                m_name = CHUNK_RE.search(line)
                m_idx = CHUNK_IDX_RE.search(line)
                cname = m_name.group(1) if m_name else ""
                cidx = int(m_idx.group(1)) if m_idx else -1

                if cname == "ID3D12CommandQueue::Wait" and cidx in skip_wait_chunk_indices:
                    skip_chunk = True
                    removed_waits += 1
                    continue

                if cname == "ID3D12CommandQueue::ExecuteCommandLists":
                    exec_seen += 1
                    if exec_seen in skip_exec_nums or (keep_exec_max is not None and exec_seen > keep_exec_max):
                        skip_chunk = True
                        removed_execs += 1
                        continue

                line = CHUNK_IDX_RE.sub(f'chunkIndex="{new_idx}"', line, count=1)
                new_idx += 1

            if skip_chunk:
                if "</chunk>" in line:
                    skip_chunk = False
                continue

            fout.write(line)

    return removed_waits, removed_execs, new_idx


def ensure_zip_link(src_zip: str, dst_zip: str) -> None:
    if os.path.exists(dst_zip):
        return
    try:
        os.link(src_zip, dst_zip)
    except OSError:
        shutil.copy2(src_zip, dst_zip)


def parse_int_set(raw: Optional[str]) -> Set[int]:
    if not raw:
        return set()
    result: Set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            result.update(range(int(a), int(b) + 1))
        else:
            result.add(int(part))
    return result


def auto_bisect_and_fix(
    renderdoccmd: str,
    base_xml: str,
    base_zip: str,
    work_dir: str,
    info: Dict,
    output_rdc: str,
    skip_waits: Set[int],
    initial_skip_execs: Set[int],
    timeout: int,
    max_skips: int,
) -> Tuple[bool, Set[int]]:
    total_execs = len(info["execs"])
    test_xml = os.path.join(work_dir, "bisect_test.zip.xml")
    test_zip = os.path.join(work_dir, "bisect_test.zip")
    test_rdc = os.path.join(work_dir, "bisect_test.rdc")
    ensure_zip_link(base_zip, test_zip)

    skip_execs = set(initial_skip_execs)

    def run_variant(s_execs: Set[int], k_max: Optional[int] = None) -> Tuple[bool, float, str]:
        patch_zipxml(base_xml, test_xml, skip_waits, s_execs, k_max)
        convert_zipxml_to_rdc(renderdoccmd, test_xml, test_rdc)
        return test_replay(renderdoccmd, test_rdc, timeout)

    print(f"[auto] First testing with removed waits={sorted(skip_waits)} and skipped execs={sorted(skip_execs)}")
    ok, elapsed, _ = run_variant(skip_execs)
    if ok:
        shutil.copy2(test_rdc, output_rdc)
        print(f"[auto] SUCCESS! Saved fixed capture to: {output_rdc}")
        return True, skip_execs

    if total_execs == 0:
        print("[auto] No ExecuteCommandLists chunks to bisect.")
        return False, skip_execs

    # Check init-only (keep_exec_max=0)
    print("[auto] Checking init-only (0 ExecuteCommandLists) ...")
    ok_init, _, _ = run_variant(skip_execs, k_max=0)
    if not ok_init:
        print("[auto] ERROR: Even with 0 ExecuteCommandLists, replay failed (issue is in resource/pipeline init).")
        return False, skip_execs

    # Iteratively find and skip the earliest hanging ExecuteCommandLists chunk
    for attempt in range(1, max_skips + 1):
        print(f"\n[auto] Bisect round {attempt}/{max_skips} (currently skipped execs: {sorted(skip_execs)})")
        active = [ex["execNum"] for ex in info["execs"] if ex["execNum"] not in skip_execs]
        lo, hi = 0, len(active) - 1
        bad_exec: Optional[int] = None
        while lo <= hi:
            mid = (lo + hi) // 2
            k_max = active[mid]
            print(f"[auto] Testing keep_exec_max={k_max} ...")
            ok_mid, _, _ = run_variant(skip_execs, k_max=k_max)
            if ok_mid:
                lo = mid + 1
            else:
                bad_exec = k_max
                hi = mid - 1

        if bad_exec is None:
            print("[auto] Could not isolate a specific failing ExecuteCommandLists chunk.")
            return False, skip_execs

        print(f"[auto] Isolated failing ExecuteCommandLists #{bad_exec}. Skipping it and re-testing full frame ...")
        skip_execs.add(bad_exec)
        ok_full, _, _ = run_variant(skip_execs)
        if ok_full:
            shutil.copy2(test_rdc, output_rdc)
            print(f"[auto] SUCCESS! Saved fixed capture to: {output_rdc}")
            return True, skip_execs

    print(f"[auto] Reached max_skips={max_skips} without a clean replay.")
    return False, skip_execs


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Diagnose and repair D3D12 RenderDoc (.rdc) replay hangs without modifying the original file."
    )
    parser.add_argument("input", help="Path to the .rdc capture file")
    parser.add_argument("-o", "--output", help="Output .rdc path (default: <input_stem>_fixed.rdc)")
    parser.add_argument("--renderdoccmd", help="Path to renderdoccmd.exe")
    parser.add_argument("--diagnose", action="store_true", help="Only inspect and print diagnostics")
    parser.add_argument("--fix-waits", action="store_true", help="Remove detected deadlocking Queue::Wait chunks")
    parser.add_argument("--fix-all-waits", action="store_true", help="Remove ALL Queue::Wait chunks")
    parser.add_argument("--skip-exec", help="Comma-separated 1-based ExecuteCommandLists indices to skip (e.g. 4 or 4,6)")
    parser.add_argument("--auto-bisect", action="store_true", help="Automatically bisect and skip hanging ExecuteCommandLists")
    parser.add_argument("--verify", action="store_true", help="Verify output .rdc with renderdoccmd replay -l 1")
    parser.add_argument("--timeout", type=int, default=90, help="Replay timeout in seconds (default: 90)")
    parser.add_argument("--max-skips", type=int, default=3, help="Max ExecuteCommandLists to skip in --auto-bisect (default: 3)")
    parser.add_argument("--keep-temp", action="store_true", help="Keep temporary zip.xml / zip files")
    args = parser.parse_args()

    rdc_in = os.path.abspath(args.input)
    if not os.path.isfile(rdc_in):
        print(f"ERROR: Input file not found: {rdc_in}", file=sys.stderr)
        return 1

    stem, ext = os.path.splitext(rdc_in)
    rdc_out = os.path.abspath(args.output) if args.output else f"{stem}_fixed{ext}"
    if os.path.normcase(rdc_out) == os.path.normcase(rdc_in):
        print("ERROR: Output path must not overwrite the original .rdc file.", file=sys.stderr)
        return 1

    renderdoccmd = find_renderdoccmd(args.renderdoccmd)
    print(f"[info] renderdoccmd : {renderdoccmd}")
    print(f"[info] input RDC    : {rdc_in}")
    if not args.diagnose:
        print(f"[info] output RDC   : {rdc_out}")

    work_dir = tempfile.mkdtemp(prefix="rdc_repair_")
    print(f"[info] temp dir     : {work_dir}")

    try:
        base_xml = os.path.join(work_dir, "capture.zip.xml")
        base_zip = os.path.join(work_dir, "capture.zip")
        convert_rdc_to_zipxml(renderdoccmd, rdc_in, base_xml)

        info = analyze_zipxml(base_xml)
        print_report(info)

        if args.diagnose:
            return 0

        skip_waits: Set[int] = set()
        if args.fix_all_waits:
            skip_waits = {w["chunkIndex"] for w in info["waits"]}
        elif args.fix_waits or args.auto_bisect:
            skip_waits = {w["chunkIndex"] for w in info["deadlockWaits"]}

        skip_execs = parse_int_set(args.skip_exec)

        if args.auto_bisect:
            ok, final_skips = auto_bisect_and_fix(
                renderdoccmd=renderdoccmd,
                base_xml=base_xml,
                base_zip=base_zip,
                work_dir=work_dir,
                info=info,
                output_rdc=rdc_out,
                skip_waits=skip_waits,
                initial_skip_execs=skip_execs,
                timeout=args.timeout,
                max_skips=args.max_skips,
            )
            print(f"[summary] removedWaits={sorted(skip_waits)}, skippedExecs={sorted(final_skips)}")
            return 0 if ok else 2

        if not skip_waits and not skip_execs:
            print("[info] Nothing to patch. Pass --fix-waits, --skip-exec, or --auto-bisect.")
            return 0

        patched_xml = os.path.join(work_dir, "patched.zip.xml")
        patched_zip = os.path.join(work_dir, "patched.zip")
        ensure_zip_link(base_zip, patched_zip)
        rw, re_, rem = patch_zipxml(base_xml, patched_xml, skip_waits, skip_execs)
        print(f"[patch] Removed {rw} Wait chunk(s), {re_} ExecuteCommandLists chunk(s). Remaining chunks: {rem}")

        convert_zipxml_to_rdc(renderdoccmd, patched_xml, rdc_out)
        print(f"[done] Saved repaired capture: {rdc_out}")

        if args.verify:
            ok, _, _ = test_replay(renderdoccmd, rdc_out, args.timeout)
            return 0 if ok else 2
        return 0
    finally:
        if args.keep_temp:
            print(f"[info] Kept temp dir: {work_dir}")
        else:
            shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
