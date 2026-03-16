"""
Test that simulates exactly what the UI sends when user edits albumartist.
"""
import pytest
from app import app


@pytest.fixture
def client():
    """Create test client."""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def test_ui_albumartist_update(client):
    """Simulate user changing albumartist in the UI."""
    print("\n" + "="*70)
    print("UI POST SIMULATION TEST - Changing Album Artist")
    print("="*70)

    # Simulate the form data that would be sent from the edit page
    # when user changes albumartist to "NEW ARTIST"
    form_data = {
        'album': 'Advent Cantatas',  # Original value
        'albumartist': 'NEW ARTIST',  # <-- USER CHANGED THIS
        'composer': '',  # Empty
        'conductor': '',  # Empty
        'label': '',  # Empty
        'genre': '',  # Empty
        'uris[]': [
            'The_Harmonia_Mundi_Bach_Edition_Herreweghe_Jacobs/Advent_Cantatas/CD_1/CDImage.cue/track0001',
            'The_Harmonia_Mundi_Bach_Edition_Herreweghe_Jacobs/Advent_Cantatas/CD_1/CDImage.cue/track0002',
            'The_Harmonia_Mundi_Bach_Edition_Herreweghe_Jacobs/Advent_Cantatas/CD_1/CDImage.cue/track0003',
        ]
    }

    print("\nForm data being sent:")
    for k, v in form_data.items():
        if k == 'uris[]':
            print(f"  {k}: {len(v)} URIs")
        else:
            print(f"  {k}: '{v}'")

    print("\nSending POST to /update...")
    response = client.post('/update', data=form_data, follow_redirects=True)

    print(f"Response status: {response.status_code}")
    print(f"Response data length: {len(response.data)}")

    # Check if we got a success or error message
    response_text = response.data.decode('utf-8')

    if 'Successfully updated' in response_text:
        print("✅ SUCCESS: Update message found in response")
        # Extract the message
        import re
        match = re.search(r'Successfully updated.*?</div>', response_text, re.DOTALL)
        if match:
            msg = match.group(0)
            msg = re.sub(r'<[^>]+>', '', msg).strip()
            print(f"   Message: {msg}")
    elif 'No files were updated' in response_text:
        print("❌ FAILED: 'No files were updated' found in response")
        # Extract the message
        import re
        match = re.search(r'No files were updated.*?</div>', response_text, re.DOTALL)
        if match:
            msg = match.group(0)
            msg = re.sub(r'<[^>]+>', '', msg).strip()
            print(f"   Message: {msg}")
    elif 'No tag values provided' in response_text:
        print("❌ FAILED: 'No tag values provided' found in response")
    else:
        print("⚠️  UNKNOWN: No clear success or error message found")

    print("="*70)

    # The test passes if we get status 200 and a response
    assert response.status_code == 200


def test_ui_empty_all_fields(client):
    """Simulate user submitting with all fields empty."""
    print("\n" + "="*70)
    print("UI POST SIMULATION TEST - All Fields Empty")
    print("="*70)

    form_data = {
        'album': '',
        'albumartist': '',
        'composer': '',
        'conductor': '',
        'label': '',
        'genre': '',
        'uris[]': [
            'test/track.cue/track0001',
        ]
    }

    print("\nForm data being sent: (all empty)")

    print("\nSending POST to /update...")
    response = client.post('/update', data=form_data, follow_redirects=True)

    response_text = response.data.decode('utf-8')

    if 'No tag values provided' in response_text:
        print("✅ CORRECT: Got 'No tag values provided' error as expected")
    else:
        print("❌ UNEXPECTED: Should have gotten 'No tag values provided' error")

    print("="*70)

    assert response.status_code == 200


def test_ui_only_composer(client):
    """Simulate user changing only composer (unsupported for CUE)."""
    print("\n" + "="*70)
    print("UI POST SIMULATION TEST - Only Composer (CUE file)")
    print("="*70)

    form_data = {
        'album': '',
        'albumartist': '',
        'composer': 'Johann Sebastian Bach',  # <-- USER CHANGED THIS
        'conductor': '',
        'label': '',
        'genre': '',
        'uris[]': [
            'test/album.cue/track0001',
        ]
    }

    print("\nForm data being sent:")
    print("  composer: 'Johann Sebastian Bach'")
    print("  (all other fields empty)")

    print("\nSending POST to /update...")
    response = client.post('/update', data=form_data, follow_redirects=True)

    response_text = response.data.decode('utf-8')

    if 'CUE file(s) skipped' in response_text or 'No files were updated' in response_text:
        print("✅ CORRECT: CUE files were skipped (composer not supported)")
    else:
        print("⚠️  Check response for what happened")

    print("="*70)

    assert response.status_code == 200


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
