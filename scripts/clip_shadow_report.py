#!/usr/bin/env python3
"""Summarize the CLIP shadow log against the camera's records and your reviews.

Run on a Mac (needs ssh access to both Pis):

    python3 scripts/clip_shadow_report.py [--pi4 pi@192.168.1.75] [--zero pi@192.168.1.201]

It reads /home/pi/bird-detector/clip_shadow.jsonl on the Pi 4 and the events
table on the camera (read-only), then shows how CLIP's verdicts compare with
YOLO's result and with the species you confirmed.
"""
import argparse
import collections
import json
import subprocess

QUERY = """
import json, sqlite3
c = sqlite3.connect("file:/home/pi/catcam_data/catcam_stats.db?mode=ro", uri=True, timeout=30)
rows = c.execute("select substr(folder,-19), classification, original_ai_classification, confirmed_species, deleted from events where detection_engine='local_ai'").fetchall()
print(json.dumps(rows))
"""


def ssh(host, command, stdin=None):
    done = subprocess.run(["ssh", "-o", "BatchMode=yes", host, command], input=stdin,
                          capture_output=True, text=True, timeout=120)
    if done.returncode:
        raise SystemExit(f"ssh {host} failed: {done.stderr.strip()}")
    return done.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pi4", default="pi@192.168.1.75")
    parser.add_argument("--zero", default="pi@192.168.1.201")
    parser.add_argument("--since", default="", help="only bursts on/after this date (YYYY-MM-DD)")
    args = parser.parse_args()

    log = [json.loads(line) for line in
           ssh(args.pi4, "cat /home/pi/bird-detector/clip_shadow.jsonl").splitlines() if line.strip()]
    events = {r[0]: r for r in json.loads(ssh(args.zero, "python3 -", QUERY))}
    latest = {}  # a re-run replaces the earlier line for the same burst
    for entry in log:
        if entry["folder"] >= args.since:
            latest[entry["folder"]] = entry
    print(f"{len(latest)} bursts in the shadow log"
          + (f" since {args.since}" if args.since else ""))
    if not latest:
        return

    seconds = [e["clip"]["seconds"] for e in latest.values()]
    print(f"CLIP time per burst: median {sorted(seconds)[len(seconds)//2]:.1f}s, max {max(seconds):.1f}s\n")

    table = collections.Counter()
    for entry in latest.values():
        table[(entry["yolo"]["classification"], entry["clip"]["verdict"])] += 1
    print("YOLO result  ->  CLIP verdict   (bursts)")
    for (yolo, clip), count in sorted(table.items()):
        print(f"  {yolo:8} -> {clip:7} {count}")

    print("\nCLIP says bird but YOLO did not (check these by eye):")
    for folder, entry in sorted(latest.items()):
        if entry["yolo"]["classification"] != "bird" and entry["clip"]["verdict"] == "bird":
            row = events.get(folder)
            note = f"you confirmed {row[3]}" if row and row[3] else "not reviewed"
            print(f"  {folder}  bird={entry['clip']['bird']:.2f}  {note}")
    print("\nCLIP says animal/squirrel:")
    for folder, entry in sorted(latest.items()):
        if entry["clip"]["verdict"] == "animal":
            print(f"  {folder}  score={entry['clip']['animal']:.2f}  YOLO={entry['yolo']['classification']}")

    ok = total = top3 = 0
    for folder, entry in latest.items():
        row = events.get(folder)
        if row and row[3] and entry["clip"]["species"]:
            guesses = [name.casefold() for name, _ in entry["clip"]["species"]]
            total += 1
            ok += guesses[0] == row[3].casefold()
            top3 += row[3].casefold() in guesses
    if total:
        print(f"\nSpecies vs your confirmations: top-1 {ok}/{total}, top-3 {top3}/{total}")


if __name__ == "__main__":
    main()
