#!/usr/bin/env python3
"""Test MPD protocol via netcat"""

import subprocess
import sys

MPD_HOST = '192.168.1.5'
MPD_PORT = '6605'


def send_mpd_command(command):
    """Send a command to MPD via netcat"""
    mpd_input = f'{command}\nclose\n'
    cmd = ['nc', MPD_HOST, MPD_PORT]

    result = subprocess.run(
        cmd,
        input=mpd_input,
        capture_output=True,
        text=True,
        timeout=10
    )

    return result.stdout, result.stderr, result.returncode


def test_simple_find():
    """Test simple find command"""
    print("=" * 60)
    print("Test 1: Simple find for Magnificat")
    print("=" * 60)

    stdout, stderr, returncode = send_mpd_command('find Album "Magnificat"')

    print(f"Return code: {returncode}")
    if stderr:
        print(f"STDERR: {stderr}")

    lines = stdout.strip().split('\n')
    print(f"\nTotal lines: {len(lines)}")
    print(f"\nFirst 20 lines:")
    for i, line in enumerate(lines[:20], 1):
        print(f"{i:3d}: {line}")

    # Count files
    file_count = sum(1 for line in lines if line.startswith('file:'))
    print(f"\nFiles found: {file_count}")

    return returncode == 0


def test_advent_cantatas():
    """Test search for Advent Cantatas"""
    print("\n" + "=" * 60)
    print("Test 2: Find Advent Cantatas with AlbumArtist")
    print("=" * 60)

    # Try exact match
    command = 'find Album "Advent Cantatas" AlbumArtist "Collegium vocale, Philippe Herreweghe"'
    print(f"\nCommand: {command}")

    stdout, stderr, returncode = send_mpd_command(command)

    print(f"Return code: {returncode}")
    if stderr:
        print(f"STDERR: {stderr}")

    lines = stdout.strip().split('\n')
    print(f"\nTotal lines: {len(lines)}")

    # Parse the response
    files = []
    current_file = {}

    for line in lines:
        if line.startswith('file:'):
            if current_file:
                files.append(current_file)
            current_file = {'file': line[6:].strip()}
        elif line.startswith('AlbumArtist:'):
            current_file['albumartist'] = line[13:].strip()
        elif line.startswith('Album:'):
            current_file['album'] = line[7:].strip()
        elif line.startswith('Artist:'):
            current_file['artist'] = line[8:].strip()
        elif line.startswith('Title:'):
            current_file['title'] = line[7:].strip()
        elif line.startswith('Track:'):
            current_file['track'] = line[7:].strip()
        elif line.startswith('Disc:'):
            current_file['disc'] = line[6:].strip()
        elif line.startswith('Genre:'):
            current_file['genre'] = line[7:].strip()
        elif line.startswith('Composer:'):
            current_file['composer'] = line[10:].strip()

    # Add last file
    if current_file:
        files.append(current_file)

    print(f"\nParsed {len(files)} files")

    if files:
        print("\nFirst file details:")
        for key, value in files[0].items():
            print(f"  {key}: {value}")

        print("\nLast file details:")
        for key, value in files[-1].items():
            print(f"  {key}: {value}")

        # Check disc numbers
        discs = set(f.get('disc', '1') for f in files)
        print(f"\nDisc numbers found: {sorted(discs)}")

    return returncode == 0


def test_composer_filter():
    """Test filtering with grep"""
    print("\n" + "=" * 60)
    print("Test 3: Filter for Composer and Conductor")
    print("=" * 60)

    command = 'find Album "Magnificat"'
    print(f"\nCommand: {command}")

    stdout, stderr, returncode = send_mpd_command(command)

    # Filter for composer and conductor
    composers = []
    conductors = []

    for line in stdout.strip().split('\n'):
        if line.startswith('Composer:'):
            composers.append(line[10:].strip())
        elif line.startswith('Conductor:'):
            conductors.append(line[11:].strip())

    print(f"\nUnique Composers: {set(composers)}")
    print(f"Unique Conductors: {set(conductors)}")

    return True


if __name__ == '__main__':
    print("\n")
    print("MPD PROTOCOL TEST SCRIPT")
    print("=" * 60)
    print(f"MPD Host: {MPD_HOST}")
    print(f"MPD Port: {MPD_PORT}")
    print("\n")

    if not test_simple_find():
        print("\n❌ Simple find FAILED")
        sys.exit(1)
    else:
        print("\n✅ Simple find PASSED")

    if not test_advent_cantatas():
        print("\n❌ Advent Cantatas test FAILED")
        sys.exit(1)
    else:
        print("\n✅ Advent Cantatas test PASSED")

    test_composer_filter()
    print("\n✅ Composer filter test complete")

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED!")
    print("=" * 60)
