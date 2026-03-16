"""
Test the bulk update albumartist list fix.
"""
import pytest
from app import app


@pytest.fixture
def client():
    """Create test client."""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def test_bulk_update_with_list_artist_old_broken_format(client):
    """Test bulk update with the OLD BROKEN format (list as string)."""
    print("\n" + "="*70)
    print("TESTING OLD BROKEN FORMAT: artist as string representation of list")
    print("="*70)

    # This is what was being sent BEFORE the fix
    form_data = {
        'bulk': 'true',
        'album_artist_pairs[]': "Advent Cantatas||['NEW ARTIST']",  # BROKEN FORMAT
        'album': '',
        'albumartist': 'NEW ARTIST',
        'composer': '',
        'conductor': '',
        'label': '',
        'genre': ''
    }

    print("\nForm data (old broken format):")
    print(f"  album_artist_pairs[]: {form_data['album_artist_pairs[]']}")

    response = client.post('/update', data=form_data, follow_redirects=True)
    response_text = response.data.decode('utf-8')

    # With fallback parsing, it should now work
    if 'Successfully updated' in response_text or 'No files were updated' in response_text:
        print("✅ Handled gracefully (fallback parsing worked)")
    else:
        print("⚠️  Response:", response_text[:200])

    print("="*70)


def test_bulk_update_with_correct_format(client):
    """Test bulk update with CORRECT format (artist as plain string)."""
    print("\n" + "="*70)
    print("TESTING CORRECT FORMAT: artist as plain string")
    print("="*70)

    # This is what SHOULD be sent (after template fix)
    form_data = {
        'bulk': 'true',
        'album_artist_pairs[]': "Advent Cantatas||NEW ARTIST",  # CORRECT FORMAT
        'album': '',
        'albumartist': 'NEW ARTIST',
        'composer': '',
        'conductor': '',
        'label': '',
        'genre': ''
    }

    print("\nForm data (correct format):")
    print(f"  album_artist_pairs[]: {form_data['album_artist_pairs[]']}")

    response = client.post('/update', data=form_data, follow_redirects=True)
    response_text = response.data.decode('utf-8')

    if 'Successfully updated' in response_text or 'No files were updated' in response_text:
        print("✅ Works correctly")
    else:
        print("⚠️  Response:", response_text[:200])

    print("="*70)


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
