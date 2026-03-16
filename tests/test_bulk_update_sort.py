"""
Test to identify valid sort fields for MYMPD_API_DATABASE_SEARCH in bulk update.
"""
import requests
from app import MYMPD_API_URL


# First, get an album to test with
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
    print("❌ Failed to get test album")
    exit(1)

albums = album_data["result"]["data"]
test_album = albums[0]

# Extract artist from list
artist = test_album["AlbumArtist"][0] if isinstance(test_album["AlbumArtist"], list) else test_album["AlbumArtist"]

print("="*60)
print("BULK UPDATE SORT FIELD TEST")
print("="*60)
print(f"Testing with: {test_album['Album']} by {artist}")
print()

# Replicate the bulk update API call with different sort fields
sort_fields_to_test = [
    "Uri",          # Current (failing)
    "uri",          # Lowercase
    "Title",        # Most common
    "Artist",       # Another option
    "Album",        # Album name
    "Last-Modified",# Timestamp
    "Added",        # Another timestamp
    "Duration",     # Track length
]

expr = f'((Album == "{test_album["Album"]}") AND (AlbumArtist == "{artist}"))'

for sort_field in sort_fields_to_test:
    params = {
        "expression": expr,
        "fields": ["Uri"],  # Only requesting Uri as in bulk update
        "sort": sort_field,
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

    try:
        response = requests.post(MYMPD_API_URL, json=payload, timeout=10)
        data = response.json()

        if "error" in data:
            error = data["error"]
            if "sort" in error.get("message", "").lower():
                print(f"❌ {sort_field:20s} - Sort validation failed: {error['message']}")
            else:
                print(f"❌ {sort_field:20s} - Other error: {error['message']}")
        else:
            tracks = data["result"].get("data", [])
            print(f"✅ {sort_field:20s} - SUCCESS! Found {len(tracks)} tracks")
            if tracks and 'uri' in tracks[0]:
                print(f"   Sample URI: {tracks[0]['uri'][:60]}...")
    except Exception as e:
        print(f"❌ {sort_field:20s} - Exception: {e}")

print()
print("="*60)
print("Testing with empty fields list (no Uri field requested)")
print("="*60)
print()

# Also test if requesting Uri in fields helps
for sort_field in ["Title", "uri", "Uri"]:
    params = {
        "expression": expr,
        "fields": [],  # Empty fields
        "sort": sort_field,
        "sortdesc": False,
        "limit": 10,
        "offset": 0
    }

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
            error = data["error"]
            print(f"❌ {sort_field:20s} (empty fields) - {error.get('message', 'Error')}")
        else:
            tracks = data["result"].get("data", [])
            has_uri = 'uri' in tracks[0] if tracks else False
            print(f"✅ {sort_field:20s} (empty fields) - SUCCESS! {len(tracks)} tracks, has uri: {has_uri}")
    except Exception as e:
        print(f"❌ {sort_field:20s} (empty fields) - Exception: {e}")

print()
print("="*60)
print("RECOMMENDATION")
print("="*60)
