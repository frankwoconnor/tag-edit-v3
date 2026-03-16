#!/usr/bin/env python3
"""Test script to validate MPC search functionality"""

import subprocess
import sys

# Configuration
MPD_HOST = '192.168.1.5'
MPD_PORT = '6605'

def test_mpc_connection():
    """Test basic MPC connection"""
    print("=" * 60)
    print("Testing MPC connection...")
    print("=" * 60)

    cmd = ['mpc', '-h', MPD_HOST, '-p', MPD_PORT, 'status']
    print(f"Command: {' '.join(cmd)}")
    print()

    result = subprocess.run(cmd, capture_output=True, text=True)
    print(f"Return code: {result.returncode}")
    print(f"STDOUT:\n{result.stdout}")
    if result.stderr:
        print(f"STDERR:\n{result.stderr}")
    print()

    return result.returncode == 0


def test_mpc_search():
    """Test MPC search with quoted arguments"""
    print("=" * 60)
    print("Testing MPC search...")
    print("=" * 60)

    album = "Advent Cantatas"
    albumartist = "Collegium vocale, Philippe Herreweghe"

    # Test with format string
    cmd = [
        'mpc', '-h', MPD_HOST, '-p', MPD_PORT,
        '-f', '%file%|||%albumartist%|||%album%|||%artist%|||%title%|||%track%|||%disc%|||%genre%|||%composer%',
        'search', 'album', album, 'albumartist', albumartist
    ]

    print(f"Searching for:")
    print(f"  Album: '{album}'")
    print(f"  Album Artist: '{albumartist}'")
    print()
    print(f"Command: {' '.join(repr(arg) for arg in cmd)}")
    print()

    result = subprocess.run(cmd, capture_output=True, text=True)
    print(f"Return code: {result.returncode}")
    print()

    if result.stderr:
        print(f"STDERR:\n{result.stderr}")
        print()

    print(f"STDOUT (first 20 lines):")
    lines = result.stdout.strip().split('\n')
    for i, line in enumerate(lines[:20], 1):
        print(f"{i:3d}: {line}")

    if len(lines) > 20:
        print(f"... and {len(lines) - 20} more lines")

    print()
    print(f"Total lines: {len(lines)}")
    print()

    # Parse first line to check format
    if lines and lines[0]:
        print("Parsing first line:")
        parts = lines[0].split('|||')
        print(f"  Number of parts: {len(parts)}")
        if len(parts) >= 9:
            print(f"  File: {parts[0]}")
            print(f"  Album Artist: {parts[1]}")
            print(f"  Album: {parts[2]}")
            print(f"  Artist: {parts[3]}")
            print(f"  Title: {parts[4]}")
            print(f"  Track: {parts[5]}")
            print(f"  Disc: {parts[6]}")
            print(f"  Genre: {parts[7]}")
            print(f"  Composer: {parts[8]}")
        else:
            print(f"  ERROR: Expected 9 parts, got {len(parts)}")
            for i, part in enumerate(parts):
                print(f"    Part {i}: {part}")

    return result.returncode == 0


def test_simple_search():
    """Test simple search without format"""
    print("=" * 60)
    print("Testing simple search (no format)...")
    print("=" * 60)

    album = "Advent Cantatas"
    albumartist = "Collegium vocale, Philippe Herreweghe"

    cmd = [
        'mpc', '-h', MPD_HOST, '-p', MPD_PORT,
        'search', 'album', album, 'albumartist', albumartist
    ]

    print(f"Command: {' '.join(repr(arg) for arg in cmd)}")
    print()

    result = subprocess.run(cmd, capture_output=True, text=True)
    print(f"Return code: {result.returncode}")
    print()

    if result.stderr:
        print(f"STDERR:\n{result.stderr}")
        print()

    print(f"STDOUT (first 10 lines):")
    lines = result.stdout.strip().split('\n')
    for i, line in enumerate(lines[:10], 1):
        print(f"{i:3d}: {line}")

    if len(lines) > 10:
        print(f"... and {len(lines) - 10} more lines")

    print()

    return result.returncode == 0


if __name__ == '__main__':
    print("\n")
    print("MPC TEST SCRIPT")
    print("=" * 60)
    print(f"MPD Host: {MPD_HOST}")
    print(f"MPD Port: {MPD_PORT}")
    print("\n")

    # Test 1: Connection
    if not test_mpc_connection():
        print("\n❌ Connection test FAILED")
        sys.exit(1)
    else:
        print("✅ Connection test PASSED\n")

    # Test 2: Simple search
    if not test_simple_search():
        print("\n❌ Simple search FAILED")
        sys.exit(1)
    else:
        print("✅ Simple search PASSED\n")

    # Test 3: Search with format
    if not test_mpc_search():
        print("\n❌ Format search FAILED")
        sys.exit(1)
    else:
        print("✅ Format search PASSED\n")

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED!")
    print("=" * 60)
