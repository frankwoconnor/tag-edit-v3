#!/usr/bin/env python3
"""Test CUE file handling"""

import sys
import os
import tempfile
sys.path.insert(0, '/Users/gartnet.mac/git/tag-edit')

from app import is_cue_track, get_cue_file_path, update_cue_file

print("=" * 60)
print("Testing CUE File Handling")
print("=" * 60)
print()

# Test 1: Detect CUE tracks
print("Test 1: Detecting CUE tracks")
test_paths = [
    ("The_Harmonia_Mundi_Bach_Edition_Herreweghe_Jacobs/Advent_Cantatas/CD_2/CDImage.cue/track0001", True),
    ("some_album/audio.flac", False),
    ("another/file.mp3", False),
    ("directory/image.cue/track0010", True),
]

for path, expected in test_paths:
    result = is_cue_track(path)
    status = "✅" if result == expected else "❌"
    print(f"  {status} {path}: {result} (expected {expected})")

print()

# Test 2: Extract CUE file path
print("Test 2: Extracting CUE file paths")
test_extractions = [
    ("The_Harmonia_Mundi_Bach_Edition_Herreweghe_Jacobs/Advent_Cantatas/CD_2/CDImage.cue/track0001",
     "The_Harmonia_Mundi_Bach_Edition_Herreweghe_Jacobs/Advent_Cantatas/CD_2/CDImage.cue"),
    ("directory/album.cue/track0005",
     "directory/album.cue"),
]

for input_path, expected in test_extractions:
    result = get_cue_file_path(input_path)
    status = "✅" if result == expected else "❌"
    print(f"  {status} Input:    {input_path}")
    print(f"      Expected: {expected}")
    print(f"      Got:      {result}")
    print()

# Test 3: Update CUE file
print("Test 3: Updating CUE file")

# Create a temporary CUE file
sample_cue = """REM CONDUCTOR "Collegium vocale, Philippe Herreweghe"
REM DISC 1
REM COMMENT "ExactAudioCopy v1.0b3"
PERFORMER "Collegium vocale, Philippe Herreweghe"
TITLE "Advent Cantatas BWV 36, 61, 62"
REM DATE 1997
REM GENRE "Classical"
FILE "CDImage.flac" WAVE
  TRACK 01 AUDIO
    TITLE "First Track"
    PERFORMER "Artist Name"
    INDEX 01 00:00:00
  TRACK 02 AUDIO
    TITLE "Second Track"
    PERFORMER "Artist Name"
    INDEX 01 05:23:45
"""

# Write to temp file
with tempfile.NamedTemporaryFile(mode='w', suffix='.cue', delete=False, encoding='utf-8') as f:
    temp_cue_path = f.name
    f.write(sample_cue)

print(f"  Created temp CUE file: {temp_cue_path}")

# Update it
new_tags = {
    'album': 'NEW ALBUM TITLE',
    'albumartist': 'NEW ARTIST NAME',
    'genre': 'Baroque',
    'composer': 'J.S. Bach'
}

print(f"  Updating with tags: {new_tags}")
result = update_cue_file(temp_cue_path, new_tags)

if result:
    print("  ✅ Update succeeded")

    # Read back and verify
    with open(temp_cue_path, 'r', encoding='utf-8') as f:
        updated_content = f.read()

    print("\n  Updated CUE file content:")
    print("  " + "-" * 56)
    for line in updated_content.split('\n')[:15]:
        print(f"  {line}")
    print("  " + "-" * 56)

    # Check if tags were updated
    checks = [
        ('TITLE "NEW ALBUM TITLE"' in updated_content, "Album title updated"),
        ('PERFORMER "NEW ARTIST NAME"' in updated_content, "Album artist updated"),
        ('REM GENRE "Baroque"' in updated_content, "Genre updated"),
        ('REM CONDUCTOR "J.S. Bach"' in updated_content, "Conductor updated"),
    ]

    print("\n  Verification:")
    all_passed = True
    for passed, description in checks:
        status = "✅" if passed else "❌"
        print(f"    {status} {description}")
        if not passed:
            all_passed = False

    if all_passed:
        print("\n  ✅ All CUE file updates verified!")
    else:
        print("\n  ❌ Some CUE file updates failed verification")
        sys.exit(1)

else:
    print("  ❌ Update failed")
    sys.exit(1)

# Cleanup
os.unlink(temp_cue_path)
print(f"\n  Cleaned up temp file")

print()
print("=" * 60)
print("✅ ALL CUE TESTS PASSED!")
print("=" * 60)
