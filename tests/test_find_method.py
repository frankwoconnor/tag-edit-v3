"""
Test to find the correct myMPD API method for listing songs.
"""
import requests
from app import MYMPD_API_URL


# Get a test album first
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

if "error" in album_data:
    print("Failed to get test album")
    exit(1)

albums = album_data["result"]["data"]
if not albums:
    print("No albums found")
    exit(1)

test_album = albums[0]
print(f"Testing with album: '{test_album['Album']}' by '{test_album['AlbumArtist']}'")
print()

# Try different method names
methods_to_try = [
    "MYMPD_API_DATABASE_SONG_LIST",
    "MYMPD_API_DATABASE_SEARCH",
    "MYMPD_API_SEARCH",
    "MYMPD_API_DATABASE_SONG_SEARCH",
    "MYMPD_API_DATABASE_TRACK_LIST",
    "MYMPD_API_SONG_LIST",
    "MYMPD_API_QUEUE_SEARCH",
]

for method in methods_to_try:
    song_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": {
            "expression": f'(Album == "{test_album["Album"]}" AND AlbumArtist == "{test_album["AlbumArtist"]}")',
            "fields": ["Title", "Artist", "Uri", "Album"],
            "sort": "Title",
            "sortdesc": False,
            "limit": 500,
            "offset": 0
        }
    }

    try:
        response = requests.post(MYMPD_API_URL, json=song_payload, timeout=10)
        song_data = response.json()

        if "error" in song_data:
            error_msg = song_data['error'].get('message', 'Unknown error')
            print(f"✗ {method}: {error_msg}")
        else:
            tracks = song_data["result"].get("data", [])
            print(f"✓ {method}: SUCCESS! Found {len(tracks)} tracks")
            if tracks:
                print(f"  Sample track: {tracks[0].get('Title', 'Unknown')}")
    except Exception as e:
        print(f"✗ {method}: Exception - {e}")

print("\n" + "="*60)
print("Testing alternative parameter structures...")
print("="*60 + "\n")

# Try MYMPD_API_DATABASE_SEARCH with different params
search_params_variants = [
    # Variant 1: Just search term
    {
        "searchstr": test_album["Album"],
        "fields": ["Title", "Artist", "Uri", "Album"],
        "sort": "Title",
        "sortdesc": False,
        "limit": 500,
        "offset": 0
    },
    # Variant 2: Filter parameter
    {
        "filter": f'(Album == "{test_album["Album"]}")',
        "fields": ["Title", "Artist", "Uri", "Album"],
        "sort": "Title",
        "sortdesc": False,
        "limit": 500,
        "offset": 0
    },
    # Variant 3: plist parameter
    {
        "plist": {
            "Album": test_album["Album"],
            "AlbumArtist": test_album["AlbumArtist"]
        },
        "fields": ["Title", "Artist", "Uri", "Album"],
        "sort": "Title",
        "sortdesc": False,
        "limit": 500,
        "offset": 0
    },
]

for i, params in enumerate(search_params_variants, 1):
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "MYMPD_API_DATABASE_SEARCH",
        "params": params
    }

    try:
        response = requests.post(MYMPD_API_URL, json=payload, timeout=10)
        data = response.json()

        if "error" in data:
            error_msg = data['error'].get('message', 'Unknown error')
            print(f"✗ Variant {i}: {error_msg}")
        else:
            tracks = data["result"].get("data", [])
            print(f"✓ Variant {i}: SUCCESS! Found {len(tracks)} tracks")
            print(f"  Params: {list(params.keys())}")
    except Exception as e:
        print(f"✗ Variant {i}: Exception - {e}")
