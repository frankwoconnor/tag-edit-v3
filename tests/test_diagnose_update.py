"""
Diagnostic test to identify why files aren't being updated.
"""
import requests
import os
from app import MYMPD_API_URL, get_phys_path, update_file_tags, MUSIC_BASE_PATH


def diagnose_update_issue():
    """Diagnose why 0 files are being updated."""
    print("="*70)
    print("FILE UPDATE DIAGNOSTIC TEST")
    print("="*70)
    print()

    # STEP 1: Get an album with tracks
    print("STEP 1: Getting test album and tracks...")
    album_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "MYMPD_API_DATABASE_ALBUM_LIST",
        "params": {
            "expression": "(Album =~ \"Advent\")",
            "fields": ["Album", "AlbumArtist"],
            "sort": "Album",
            "sortdesc": False,
            "limit": 1,
            "offset": 0
        }
    }

    response = requests.post(MYMPD_API_URL, json=album_payload, timeout=10)
    album_data = response.json()

    if "error" in album_data or not album_data.get("result", {}).get("data"):
        print("  ❌ Failed to get test album")
        return False

    albums = album_data["result"]["data"]
    test_album = albums[0]
    artist = test_album["AlbumArtist"][0] if isinstance(test_album["AlbumArtist"], list) else test_album["AlbumArtist"]

    print(f"  ✓ Album: {test_album['Album']}")
    print(f"  ✓ Artist: {artist}")
    print()

    # STEP 2: Get tracks (simulating bulk update)
    print("STEP 2: Getting tracks (simulating bulk update)...")
    expr = f'((Album == "{test_album["Album"]}") AND (AlbumArtist == "{artist}"))'

    params = {
        "expression": expr,
        "fields": ["Title", "uri"],
        "sort": "Title",
        "sortdesc": False,
        "limit": 1000,
        "offset": 0
    }

    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "MYMPD_API_DATABASE_SEARCH",
        "params": params
    }

    response = requests.post(MYMPD_API_URL, json=payload, timeout=10)
    track_data = response.json()

    if "error" in track_data:
        print(f"  ❌ API Error: {track_data['error']}")
        return False

    tracks = track_data["result"].get("data", [])
    print(f"  ✓ Retrieved {len(tracks)} tracks")

    # Collect URIs like the app does
    uris = [t.get("uri", t.get("Uri")) for t in tracks]
    print(f"  ✓ Collected {len(uris)} URIs")
    print()

    # STEP 3: Check first few URIs
    print("STEP 3: Examining URIs and paths...")
    print(f"  Music base path: {MUSIC_BASE_PATH}")
    print()

    for i, uri in enumerate(uris[:3], 1):
        print(f"  URI {i}:")
        print(f"    Raw URI: {uri}")

        # Convert to physical path
        try:
            phys_path = get_phys_path(uri)
            print(f"    Physical path: {phys_path}")

            # Check if file exists
            exists = os.path.exists(phys_path)
            print(f"    File exists: {exists}")

            if exists:
                print(f"    ✓ File found")
            else:
                print(f"    ❌ File NOT found")

                # Try to figure out why
                dir_path = os.path.dirname(phys_path)
                dir_exists = os.path.exists(dir_path)
                print(f"    Directory exists: {dir_exists}")

                if dir_exists:
                    # List what IS in the directory
                    try:
                        files = os.listdir(dir_path)
                        print(f"    Files in directory: {files[:5]}")
                    except Exception as e:
                        print(f"    Cannot list directory: {e}")
        except Exception as e:
            print(f"    ❌ Error converting path: {e}")

        print()

    # STEP 4: Test the deduplication logic
    print("STEP 4: Testing deduplication logic...")
    processed_paths = set()

    for uri in uris:
        if not uri:
            print(f"  ⚠️  Empty URI encountered")
            continue

        path = get_phys_path(uri)
        if path in processed_paths:
            print(f"  ℹ️  Duplicate path skipped: {path[:60]}...")
            continue
        processed_paths.add(path)

    print(f"  ✓ {len(processed_paths)} unique paths to update")
    print(f"  ℹ️  {len(uris) - len(processed_paths)} duplicates removed")
    print()

    # STEP 5: Test actual file update
    print("STEP 5: Testing file update on first file...")

    if not processed_paths:
        print("  ❌ No paths to test!")
        return False

    test_path = list(processed_paths)[0]
    print(f"  Test path: {test_path}")

    if not os.path.exists(test_path):
        print(f"  ❌ File does not exist - cannot test update")
        return False

    # Try a dry-run update
    test_tags = {
        "album": test_album["Album"],
        "albumartist": artist,
        "genre": "Test Genre"
    }

    print(f"  Attempting update with tags: {test_tags}")

    try:
        result = update_file_tags(test_path, test_tags)
        if result:
            print(f"  ✓ Update function returned: {result}")
        else:
            print(f"  ❌ Update function returned: {result}")
    except Exception as e:
        print(f"  ❌ Update function raised exception: {e}")
        import traceback
        traceback.print_exc()

    print()

    # STEP 6: Summary
    print("="*70)
    print("DIAGNOSTIC SUMMARY")
    print("="*70)
    print(f"URIs collected: {len(uris)}")
    print(f"Unique paths: {len(processed_paths)}")
    print(f"Music base path: {MUSIC_BASE_PATH}")
    print()

    # Check if base path exists
    if os.path.exists(MUSIC_BASE_PATH):
        print(f"✓ Base path exists")
    else:
        print(f"❌ BASE PATH DOES NOT EXIST!")
        print(f"   This is likely the problem!")
        print(f"   Current setting: {MUSIC_BASE_PATH}")
        print(f"   Please update MUSIC_BASE_PATH in app.py")

    print("="*70)


if __name__ == '__main__':
    try:
        diagnose_update_issue()
    except Exception as e:
        print(f"❌ EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
