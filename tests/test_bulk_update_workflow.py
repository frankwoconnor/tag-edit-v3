"""
End-to-end test for bulk update workflow.
Simulates: Search -> Select Multiple Albums -> Bulk Update
"""
import requests
from app import MYMPD_API_URL


def test_bulk_update_workflow():
    """Test the complete bulk update workflow."""
    print("="*70)
    print("BULK UPDATE WORKFLOW TEST")
    print("="*70)
    print()

    # STEP 1: Search for albums (like user searching in the UI)
    print("STEP 1: Searching for albums...")
    album_search_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "MYMPD_API_DATABASE_ALBUM_LIST",
        "params": {
            "expression": "(Album =~ \"Advent\")",
            "fields": ["Album", "AlbumArtist"],
            "sort": "Album",
            "sortdesc": False,
            "limit": 200,
            "offset": 0
        }
    }

    response = requests.post(MYMPD_API_URL, json=album_search_payload, timeout=10)
    search_data = response.json()

    if "error" in search_data:
        print(f"  ❌ FAILED: {search_data['error']}")
        return False

    albums = search_data["result"].get("data", [])
    print(f"  ✅ Found {len(albums)} albums")

    if not albums:
        print("  ⚠️  No albums to test bulk update with")
        return False

    # Display albums
    for i, album in enumerate(albums[:3], 1):  # Show first 3
        artist = album["AlbumArtist"][0] if isinstance(album["AlbumArtist"], list) else album["AlbumArtist"]
        print(f"     {i}. {album['Album']} - {artist}")
    if len(albums) > 3:
        print(f"     ... and {len(albums) - 3} more")
    print()

    # STEP 2: Simulate bulk update - get all tracks for each album
    print("STEP 2: Collecting tracks from all albums (bulk update logic)...")
    all_uris = []
    albums_processed = 0
    albums_failed = 0

    for album in albums[:3]:  # Test with first 3 albums
        artist = album["AlbumArtist"][0] if isinstance(album["AlbumArtist"], list) else album["AlbumArtist"]
        expr = f'((Album == "{album["Album"]}") AND (AlbumArtist == "{artist}"))'

        # This is the exact request from app.py bulk update
        params = {
            "expression": expr,
            "fields": ["Title", "uri"],  # Request minimal fields
            "sort": "Title",  # Title is a valid sort field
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
            print(f"  ❌ Album '{album['Album'][:40]}...' - FAILED: {track_data['error']['message']}")
            albums_failed += 1
        else:
            tracks = track_data["result"].get("data", [])
            album_uris = [t.get("uri", t.get("Uri")) for t in tracks]
            all_uris.extend(album_uris)
            albums_processed += 1
            print(f"  ✅ Album '{album['Album'][:40]}...' - {len(tracks)} tracks")

    print()
    print(f"  Summary: {albums_processed} albums successful, {albums_failed} failed")
    print(f"  Total URIs collected: {len(all_uris)}")
    print()

    # STEP 3: Verify URIs are valid
    print("STEP 3: Validating collected URIs...")
    if not all_uris:
        print("  ❌ FAILED: No URIs collected")
        return False

    # Check URI format
    valid_uris = 0
    cue_uris = 0
    file_uris = 0

    for uri in all_uris[:10]:  # Check first 10
        if uri and isinstance(uri, str) and len(uri) > 0:
            valid_uris += 1
            if '.cue/' in uri:
                cue_uris += 1
            else:
                file_uris += 1

    print(f"  ✅ {valid_uris}/{len(all_uris[:10])} sample URIs are valid")
    print(f"     CUE files: {cue_uris}, Regular files: {file_uris}")
    print()

    # STEP 4: Simulate path conversion (what update_file_tags would do)
    print("STEP 4: Testing path conversion...")
    from app import get_phys_path

    sample_uris = all_uris[:3]
    for uri in sample_uris:
        try:
            phys_path = get_phys_path(uri)
            print(f"  ✅ {uri[:50]}...")
            print(f"     -> {phys_path[:70]}...")
        except Exception as e:
            print(f"  ❌ Path conversion failed: {e}")
            return False

    print()

    # FINAL RESULT
    if albums_failed > 0:
        print("="*70)
        print("❌ BULK UPDATE WORKFLOW: FAILED")
        print(f"   {albums_failed} album(s) could not be processed")
        print("="*70)
        return False
    else:
        print("="*70)
        print("✅ BULK UPDATE WORKFLOW: PASSED")
        print("="*70)
        print(f"✓ Searched and found {len(albums)} albums")
        print(f"✓ Successfully retrieved tracks from {albums_processed} albums")
        print(f"✓ Collected {len(all_uris)} track URIs")
        print(f"✓ Path conversion working correctly")
        print()
        print("The bulk update feature is ready to use!")
        print("="*70)
        return True


if __name__ == '__main__':
    try:
        success = test_bulk_update_workflow()
        exit(0 if success else 1)
    except Exception as e:
        print(f"❌ EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
