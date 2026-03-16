"""
Examine the actual data structure returned by ALBUM_LIST.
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
        "limit": 5,
        "offset": 0
    }
}

response = requests.post(MYMPD_API_URL, json=album_payload, timeout=10)
album_data = response.json()

print("="*60)
print("ALBUM_LIST Response:")
print("="*60)
print(json.dumps(album_data, indent=2))
print()

if "result" in album_data and "data" in album_data["result"]:
    albums = album_data["result"]["data"]
    print(f"Found {len(albums)} albums")
    print()

    for i, album in enumerate(albums, 1):
        print(f"Album {i}:")
        print(f"  Album: {album.get('Album')}")
        print(f"  AlbumArtist type: {type(album.get('AlbumArtist'))}")
        print(f"  AlbumArtist value: {album.get('AlbumArtist')}")
        print()

        # If AlbumArtist is a list, use the first element
        if isinstance(album.get('AlbumArtist'), list):
            artist = album['AlbumArtist'][0] if album['AlbumArtist'] else ""
        else:
            artist = album.get('AlbumArtist', '')

        print(f"  Using artist string: '{artist}'")
        print()

        # Try to get songs with this album using DATABASE_SEARCH
        print(f"  Trying MYMPD_API_DATABASE_SEARCH...")

        # Try different expression formats
        expressions = [
            f'(Album == "{album["Album"]}" AND AlbumArtist == "{artist}")',
            f'((Album == "{album["Album"]}") AND (AlbumArtist == "{artist}"))',
            f'(Album == "{album["Album"]}")',
        ]

        for expr_idx, expr in enumerate(expressions, 1):
            song_payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "MYMPD_API_DATABASE_SEARCH",
                "params": {
                    "expression": expr,
                    "fields": ["Title", "Artist", "Uri", "Album"],
                    "sort": "Title",
                    "sortdesc": False,
                    "limit": 10,
                    "offset": 0
                }
            }

            try:
                response = requests.post(MYMPD_API_URL, json=song_payload, timeout=10)
                song_data = response.json()

                if "error" in song_data:
                    error_msg = song_data['error'].get('message', 'Unknown')
                    error_data = song_data['error'].get('data', {})
                    print(f"    Expression {expr_idx}: ✗ {error_msg}")
                    if error_data:
                        print(f"      Error data: {error_data}")
                else:
                    tracks = song_data["result"].get("data", [])
                    print(f"    Expression {expr_idx}: ✓ Found {len(tracks)} tracks")
                    if tracks:
                        print(f"      Sample: {tracks[0].get('Title', 'Unknown')}")
                        break  # Success, no need to try other expressions
            except Exception as e:
                print(f"    Expression {expr_idx}: ✗ Exception - {e}")

        print()
        print("-" * 60)
        print()

        # Only test first album
        if i >= 1:
            break
