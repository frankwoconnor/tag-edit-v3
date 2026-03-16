"""
End-to-end test simulating the complete user workflow.
"""
import requests
from app import MYMPD_API_URL


def test_complete_workflow():
    """Test the complete workflow: search albums, select album, get tracks."""
    print("="*60)
    print("END-TO-END TEST: Complete Tag Editor Workflow")
    print("="*60)
    print()

    # Step 1: Search for albums
    print("STEP 1: Searching for albums containing 'Advent'...")
    album_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "MYMPD_API_DATABASE_ALBUM_LIST",
        "params": {
            "expression": "(Album =~ \"Advent\")",
            "fields": ["Album", "AlbumArtist"],
            "sort": "Album",
            "sortdesc": False,
            "limit": 100,
            "offset": 0
        }
    }

    response = requests.post(MYMPD_API_URL, json=album_payload, timeout=10)
    album_data = response.json()

    if "error" in album_data:
        print(f"✗ FAILED: {album_data['error']}")
        return False

    albums = album_data["result"].get("data", [])
    print(f"✓ SUCCESS: Found {len(albums)} albums")

    if not albums:
        print("✗ FAILED: No albums to test with")
        return False

    test_album = albums[0]
    print(f"  Selected album: '{test_album['Album']}'")

    # AlbumArtist is returned as a list
    artist = test_album["AlbumArtist"][0] if isinstance(test_album["AlbumArtist"], list) else test_album["AlbumArtist"]
    print(f"  Album artist: '{artist}'")
    print()

    # Step 2: Get tracks for selected album (simulating clicking "Edit")
    print("STEP 2: Getting tracks for selected album...")
    song_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "MYMPD_API_DATABASE_SEARCH",
        "params": {
            "expression": f'((Album == "{test_album["Album"]}") AND (AlbumArtist == "{artist}"))',
            "fields": ["Title", "Artist", "Uri", "Album"],
            "sort": "Title",
            "sortdesc": False,
            "limit": 500,
            "offset": 0
        }
    }

    response = requests.post(MYMPD_API_URL, json=song_payload, timeout=10)
    song_data = response.json()

    if "error" in song_data:
        print(f"✗ FAILED: {song_data['error']}")
        return False

    tracks = song_data["result"].get("data", [])
    print(f"✓ SUCCESS: Found {len(tracks)} tracks")

    if not tracks:
        print("✗ FAILED: No tracks found")
        return False

    # Step 3: Verify track data has required fields
    print()
    print("STEP 3: Verifying track data...")
    first_track = tracks[0]

    required_fields = ['Title', 'uri']
    missing_fields = [f for f in required_fields if f not in first_track]

    if missing_fields:
        print(f"✗ FAILED: Missing required fields: {missing_fields}")
        print(f"  Available fields: {list(first_track.keys())}")
        return False

    print(f"✓ SUCCESS: All required fields present")
    print(f"  Sample track title: {first_track['Title'][:50]}...")
    print(f"  Sample track uri: {first_track['uri'][:50]}...")

    # Step 4: Check for CUE files
    print()
    print("STEP 4: Checking file types...")
    cue_count = sum(1 for t in tracks if '.cue' in t.get('uri', ''))
    file_count = len(tracks) - cue_count
    print(f"  CUE tracks: {cue_count}")
    print(f"  Regular files: {file_count}")

    # Step 5: Summary
    print()
    print("="*60)
    print("✓ END-TO-END TEST PASSED")
    print("="*60)
    print(f"Album: {test_album['Album']}")
    print(f"Artist: {artist}")
    print(f"Tracks: {len(tracks)}")
    print(f"Expression syntax: ((Album == \"...\") AND (AlbumArtist == \"...\"))")
    print(f"API Method: MYMPD_API_DATABASE_SEARCH")
    print(f"Field case: uri (lowercase)")
    print()

    return True


if __name__ == '__main__':
    try:
        success = test_complete_workflow()
        exit(0 if success else 1)
    except Exception as e:
        print(f"✗ EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
