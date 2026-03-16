#!/usr/bin/env python3
"""Test different MPC format approaches"""

import subprocess

MPD_HOST = '192.168.1.5'
MPD_PORT = '6605'

def test_format_1():
    """Test with search + format"""
    print("\n" + "=" * 60)
    print("Test 1: Using -f with search")
    print("=" * 60)

    cmd = [
        'mpc', '-h', MPD_HOST, '-p', MPD_PORT,
        '-f', '%file%|||%albumartist%|||%album%',
        'search', 'album', 'Advent Cantatas'
    ]

    print(f"Command: {' '.join(repr(arg) for arg in cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    print(f"\nFirst 3 lines:")
    for line in result.stdout.strip().split('\n')[:3]:
        print(f"  {line}")
    print()


def test_format_2():
    """Test with searchplay + format"""
    print("\n" + "=" * 60)
    print("Test 2: Using list with filter")
    print("=" * 60)

    cmd = [
        'mpc', '-h', MPD_HOST, '-p', MPD_PORT,
        'list', 'file', 'album', 'Advent Cantatas'
    ]

    print(f"Command: {' '.join(repr(arg) for arg in cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    print(f"\nFirst 3 lines:")
    for line in result.stdout.strip().split('\n')[:3]:
        print(f"  {line}")
    print()


def test_format_3():
    """Test find command"""
    print("\n" + "=" * 60)
    print("Test 3: Using find")
    print("=" * 60)

    cmd = [
        'mpc', '-h', MPD_HOST, '-p', MPD_PORT,
        '-f', '%file%|||%albumartist%|||%album%|||%title%',
        'find', 'album', 'Advent Cantatas'
    ]

    print(f"Command: {' '.join(repr(arg) for arg in cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    print(f"\nFirst 3 lines:")
    for line in result.stdout.strip().split('\n')[:3]:
        print(f"  {line}")
    print()


def test_format_4():
    """Test with playlist approach"""
    print("\n" + "=" * 60)
    print("Test 4: Search then get metadata separately")
    print("=" * 60)

    # First search for files
    cmd = [
        'mpc', '-h', MPD_HOST, '-p', MPD_PORT,
        'search', 'album', 'Advent Cantatas', 'albumartist', 'Collegium vocale, Philippe Herreweghe'
    ]

    print(f"Search command: {' '.join(repr(arg) for arg in cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    files = result.stdout.strip().split('\n')
    print(f"\nFound {len(files)} files")
    print(f"First file: {files[0] if files else 'none'}")

    # Now try to get metadata for first file
    if files and files[0]:
        print("\nTrying to get metadata for first file...")
        # Can we use mpc to get file info?
        cmd2 = [
            'mpc', '-h', MPD_HOST, '-p', MPD_PORT,
            '-f', '%file%|||%title%|||%artist%',
            'search', 'filename', files[0]
        ]
        print(f"Metadata command: {' '.join(repr(arg) for arg in cmd2)}")
        result2 = subprocess.run(cmd2, capture_output=True, text=True)
        print(f"Result: {result2.stdout.strip().split(chr(10))[0] if result2.stdout else 'none'}")


if __name__ == '__main__':
    test_format_1()
    test_format_2()
    test_format_3()
    test_format_4()
