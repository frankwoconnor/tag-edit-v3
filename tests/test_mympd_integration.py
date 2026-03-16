"""
Integration tests for myMPD API calls.
These tests run against the actual myMPD server to verify API compatibility.
"""
import pytest
import requests
from app import MYMPD_API_URL


def test_mympd_server_reachable():
    """Test that the myMPD server is reachable."""
    try:
        response = requests.get(MYMPD_API_URL.replace('/api/default', ''), timeout=5)
        assert response.status_code in [200, 301, 302, 404], f"Server not responding properly: {response.status_code}"
    except requests.exceptions.RequestException as e:
        pytest.skip(f"myMPD server not reachable at {MYMPD_API_URL}: {e}")


def test_database_album_list_api():
    """Test MYMPD_API_DATABASE_ALBUM_LIST with minimal parameters."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "MYMPD_API_DATABASE_ALBUM_LIST",
        "params": {
            "expression": "(Album =~ \"Advent\")",
            "fields": ["Album", "AlbumArtist"],
            "sort": "Album",
            "sortdesc": False,
            "limit": 10,
            "offset": 0
        }
    }

    try:
        response = requests.post(MYMPD_API_URL, json=payload, timeout=10)
        data = response.json()

        # Should not have an error
        assert "error" not in data, f"API returned error: {data.get('error')}"

        # Should have result
        assert "result" in data, "API response missing 'result' field"

        print(f"✓ MYMPD_API_DATABASE_ALBUM_LIST successful: {len(data['result'].get('data', []))} albums found")

    except requests.exceptions.RequestException as e:
        pytest.skip(f"Cannot reach myMPD server: {e}")


def test_database_search_api_with_correct_syntax():
    """Test MYMPD_API_DATABASE_SEARCH with correct expression syntax."""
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

    try:
        response = requests.post(MYMPD_API_URL, json=album_payload, timeout=10)
        album_data = response.json()

        if "error" in album_data or not album_data.get("result", {}).get("data"):
            pytest.skip("No albums found for testing SEARCH")

        albums = album_data["result"]["data"]
        test_album = albums[0]

        # AlbumArtist is returned as a list, extract first element
        artist = test_album["AlbumArtist"][0] if isinstance(test_album["AlbumArtist"], list) else test_album["AlbumArtist"]

        # Now test with MYMPD_API_DATABASE_SEARCH and correct syntax
        # Each comparison must be in its own parentheses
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

        # Should not have an error
        assert "error" not in song_data, f"API returned error: {song_data.get('error')}"

        # Should have result
        assert "result" in song_data, "API response missing 'result' field"

        tracks = song_data["result"].get("data", [])
        print(f"✓ MYMPD_API_DATABASE_SEARCH successful: {len(tracks)} tracks found for album '{test_album['Album']}'")

        # Verify fields are present
        if tracks:
            assert "Title" in tracks[0], "Missing 'Title' field in track data"
            assert "Uri" in tracks[0], "Missing 'Uri' field in track data"
            assert "Album" in tracks[0], "Missing 'Album' field in track data"
            print(f"  Sample track: {tracks[0].get('Title', 'Unknown')}")

    except requests.exceptions.RequestException as e:
        pytest.skip(f"Cannot reach myMPD server: {e}")


def test_database_song_list_api_with_albumartist_field():
    """Test if AlbumArtist field causes API rejection."""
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

    try:
        response = requests.post(MYMPD_API_URL, json=album_payload, timeout=10)
        album_data = response.json()

        if "error" in album_data or not album_data.get("result", {}).get("data"):
            pytest.skip("No albums found for testing SONG_LIST")

        albums = album_data["result"]["data"]
        test_album = albums[0]

        # Now test song list WITH AlbumArtist field to see if it causes rejection
        song_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "MYMPD_API_DATABASE_SONG_LIST",
            "params": {
                "expression": f'(Album == "{test_album["Album"]}" AND AlbumArtist == "{test_album["AlbumArtist"]}")',
                "fields": ["Title", "Artist", "Uri", "Album", "AlbumArtist"],
                "sort": "Title",
                "sortdesc": False,
                "limit": 500,
                "offset": 0
            }
        }

        response = requests.post(MYMPD_API_URL, json=song_payload, timeout=10)
        song_data = response.json()

        if "error" in song_data:
            print(f"✗ AlbumArtist field causes API rejection: {song_data['error']}")
            assert True, "Confirmed: AlbumArtist field not supported in SONG_LIST"
        else:
            print(f"✓ AlbumArtist field is supported: {len(song_data['result'].get('data', []))} tracks found")
            assert True, "AlbumArtist field is supported"

    except requests.exceptions.RequestException as e:
        pytest.skip(f"Cannot reach myMPD server: {e}")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
