#!/usr/bin/env python3
"""Test script to verify MPD search and grouping"""

import subprocess
import sys

# Configuration
MPD_HOST = "192.168.1.5"
MPD_PORT = "6605"

# Tag scheme
TAG_SCHEME = {
    "album": {"mpd": "album"},
    "albumartist": {"mpd": "albumartist"},
    "artist": {"mpd": "artist"},
    "title": {"mpd": "title"},
    "track": {"mpd": "track"},
    "disc": {"mpd": "disc"},
    "genre": {"mpd": "genre"},
    "composer": {"mpd": "composer"},
    "conductor": {"mpd": "conductor"},
    "label": {"mpd": "label"},
}

ALBUM_TAGS = {
    k: v for k, v in TAG_SCHEME.items() if v.get("level", "album") in ("album", "both")
}


def send_mpd_command(command):
    """Send a command to MPD via netcat"""
    mpd_input = f"{command}\nclose\n"
    cmd = ["nc", MPD_HOST, MPD_PORT]
    result = subprocess.run(
        cmd, input=mpd_input, capture_output=True, text=True, timeout=30
    )
    return result.stdout, result.stderr, result.returncode


def test_search(query, label):
    """Test a search query"""
    print(f"\n{'=' * 60}")
    print(f"TEST: {label}")
    print(f"Query: {query}")
    print(f"{'=' * 60}")

    stdout, stderr, returncode = send_mpd_command(query)

    if returncode != 0:
        print(f"ERROR: {stderr}")
        return

    # Parse response
    tracks = []
    current_track = {}

    for line in stdout.strip().split("\n"):
        if not line.strip() or line.strip() == "OK":
            continue

        if line.startswith("file:"):
            if current_track:
                tracks.append(current_track)
            current_track = {"file": line[6:].strip()}
        else:
            for tag_key, tag_info in TAG_SCHEME.items():
                mpd_key = tag_info.get("mpd")
                if mpd_key and line.lower().startswith(f"{mpd_key.lower()}:"):
                    current_track[tag_key] = line[len(mpd_key) + 1 :].strip()
                    break

    # Add last track
    if current_track and "file" in current_track:
        tracks.append(current_track)

    print(f"Total tracks parsed: {len(tracks)}")

    # Group by album/albumartist
    groups = {}
    for track in tracks:
        album = track.get("album", "")
        albumartist = track.get("albumartist", "")
        key = (album, albumartist)

        if key not in groups:
            groups[key] = {"tracks": []}
            for tag_key in ALBUM_TAGS:
                groups[key][tag_key] = track.get(tag_key, "")
        groups[key]["tracks"].append(track)

    print(f"Total albums grouped: {len(groups)}")
    print("\nAlbums found:")
    for key, group in sorted(groups.items(), key=lambda x: x[0][0]):
        album, artist = key
        print(f"  - '{album[:40]}' by '{artist[:30]}' ({len(group['tracks'])} tracks)")


if __name__ == "__main__":
    # Test 1: Search by albumartist (exact)
    test_search(
        'find AlbumArtist "Collegium vocale, Philippe Herreweghe"',
        "Find exact AlbumArtist",
    )

    # Test 2: Search by albumartist (partial)
    test_search('search AlbumArtist "Collegium vocale"', "Search partial AlbumArtist")

    # Test 3: Search both album and albumartist
    test_search(
        'search Album "Advent Cantatas" AlbumArtist "Collegium vocale"',
        "Search Album + AlbumArtist",
    )
