#!/usr/bin/env python3
"""Test the app's search functionality"""

import sys
sys.path.insert(0, '/Users/gartnet.mac/git/tag-edit')

from app import run_mpc_search, send_mpd_command

print("=" * 60)
print("Testing app.py search functionality")
print("=" * 60)
print()

# Test 1: Search for Advent Cantatas
print("Test 1: Searching for Advent Cantatas...")
tracks = run_mpc_search("Advent Cantatas", "Collegium vocale, Philippe Herreweghe")

print(f"\nFound {len(tracks)} tracks")

if tracks:
    print("\nFirst track:")
    for key, value in tracks[0].items():
        print(f"  {key}: {value}")

    print("\nLast track:")
    for key, value in tracks[-1].items():
        print(f"  {key}: {value}")

    # Check disc numbers
    discs = sorted(set(t['disc'] for t in tracks))
    print(f"\nDiscs: {discs}")
    print(f"Is multi-disc: {len(discs) > 1 or any(d != '1' for d in discs)}")

    # Group by disc
    from collections import defaultdict
    by_disc = defaultdict(list)
    for track in tracks:
        by_disc[track['disc']].append(track)

    print(f"\nTracks per disc:")
    for disc in sorted(by_disc.keys()):
        print(f"  Disc {disc}: {len(by_disc[disc])} tracks")

    print("\n✅ Search test PASSED")
else:
    print("\n❌ Search test FAILED - no tracks found")
    sys.exit(1)

print("\n" + "=" * 60)
print("SUCCESS!")
print("=" * 60)
