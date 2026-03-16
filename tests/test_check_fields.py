"""
Check what fields are actually returned by DATABASE_SEARCH.
"""
import requests
import json
from app import MYMPD_API_URL


# Get a test album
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
    print("No albums found")
    exit(1)

albums = album_data["result"]["data"]
test_album = albums[0]

# AlbumArtist is returned as a list
artist = test_album["AlbumArtist"][0] if isinstance(test_album["AlbumArtist"], list) else test_album["AlbumArtist"]

print(f"Testing with album: '{test_album['Album']}' by '{artist}'")
print()

# Test with MYMPD_API_DATABASE_SEARCH
song_payload = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "MYMPD_API_DATABASE_SEARCH",
    "params": {
        "expression": f'((Album == "{test_album["Album"]}") AND (AlbumArtist == "{artist}"))',
        "fields": ["Title", "Artist", "Uri", "Album"],
        "sort": "Title",
        "sortdesc": False,
        "limit": 3,
        "offset": 0
    }
}

response = requests.post(MYMPD_API_URL, json=song_payload, timeout=10)
song_data = response.json()

print("Full response:")
print(json.dumps(song_data, indent=2))
print()

if "result" in song_data and "data" in song_data["result"]:
    tracks = song_data["result"]["data"]
    print(f"Found {len(tracks)} tracks")
    print()

    for i, track in enumerate(tracks, 1):
        print(f"Track {i}:")
        print(f"  Fields: {list(track.keys())}")
        print(f"  Title: {track.get('Title', 'N/A')}")
        print(f"  uri (lowercase): {track.get('uri', 'N/A')}")
        print(f"  Uri (uppercase): {track.get('Uri', 'N/A')}")
        print()
