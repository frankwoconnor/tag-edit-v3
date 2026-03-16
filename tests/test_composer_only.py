"""
Test what happens when user changes only the composer tag.
"""
import os
from app import get_phys_path, update_file_tags


def test_composer_only_update():
    """Test updating only composer tag."""
    print("="*70)
    print("COMPOSER-ONLY UPDATE TEST")
    print("="*70)
    print()

    # Simulate user filling in ONLY composer field
    tags = {
        "album": "",
        "albumartist": "",
        "composer": "Johann Sebastian Bach",  # Only this filled in
        "conductor": "",
        "label": "",
        "genre": ""
    }

    print("Tags submitted (only composer filled in):")
    for k, v in tags.items():
        if v:
            print(f"  ✓ {k}: '{v}'")
        else:
            print(f"  ✗ {k}: (empty)")
    print()

    # Test with a real CUE file path
    test_uri = "The_Harmonia_Mundi_Bach_Edition_Herreweghe_Jacobs/Advent_Cantatas/CD_1/CDImage.cue/track0001"
    path = get_phys_path(test_uri)

    print(f"Test file: {path}")
    print(f"File exists: {os.path.exists(path)}")
    print()

    if not os.path.exists(path):
        print("❌ File doesn't exist - test cannot continue")
        print(f"   Please check MUSIC_BASE_PATH setting")
        return

    # Check file extension
    ext = os.path.splitext(path)[1].lower()
    print(f"File extension: {ext}")
    print()

    # Attempt update
    print("Attempting update...")
    try:
        result = update_file_tags(path, tags)
        print(f"Update result: {result}")
    except Exception as e:
        print(f"❌ Exception occurred: {e}")
        import traceback
        traceback.print_exc()
        return

    print()
    print("="*70)
    print("ANALYSIS")
    print("="*70)

    if ext == ".cue":
        print("❌ PROBLEM IDENTIFIED:")
        print("   CUE files ONLY support 'album' and 'albumartist' tags")
        print("   The 'composer' tag is NOT written to CUE files")
        print()
        print("   CUE file format only has:")
        print("     - TITLE (maps to 'album')")
        print("     - PERFORMER (maps to 'albumartist')")
        print()
        print("   Other tags like composer, conductor, label, genre")
        print("   can only be written to FLAC/MP3 files, not CUE sheets.")
        print()
        print("SOLUTION:")
        print("   If you want to update composer, you need to either:")
        print("   1. Also update 'album' or 'albumartist' (which CUE supports)")
        print("   2. Convert your CUE+WAV/FLAC to individual FLAC files")
        print()
    else:
        print("✓ This file type supports composer tag")
        if result:
            print("✓ Update succeeded")
        else:
            print("❌ Update failed - check logs for reason")

    print("="*70)


if __name__ == '__main__':
    test_composer_only_update()
