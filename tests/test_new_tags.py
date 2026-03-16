"""
Test new tags: disc and work
"""
import tempfile
import os
from app import update_file_tags

def test_cue_with_new_tags():
    """Test that disc and work tags are written to CUE files."""
    cue_content = """FILE "album.flac" WAVE
  TRACK 01 AUDIO
    TITLE "Track 1"
    PERFORMER "Artist"
    INDEX 01 00:00:00
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.cue', delete=False, encoding='utf-8') as f:
        f.write(cue_content)
        temp_path = f.name

    try:
        # Update with new tags
        tags = {
            "disc": "1",
            "work": "Symphony No. 9",
            "composer": "Beethoven"
        }

        result = update_file_tags(temp_path, tags)
        assert result is True, "Update should succeed"

        # Read back
        with open(temp_path, 'r', encoding='utf-8') as f:
            content = f.read()

        print("\n" + "="*70)
        print("Updated CUE file content:")
        print("="*70)
        print(content)
        print("="*70)

        # Verify tags are present
        assert 'REM DISC 1' in content, "DISC tag should be present"
        assert 'REM WORK "Symphony No. 9"' in content, "WORK tag should be present"
        assert 'REM COMPOSER "Beethoven"' in content, "COMPOSER tag should be present"

        print("\n✅ All new tags written correctly to CUE file!")
        print("  - REM DISC 1")
        print("  - REM WORK \"Symphony No. 9\"")
        print("  - REM COMPOSER \"Beethoven\"")

    finally:
        os.unlink(temp_path)


def test_tag_scheme_completeness():
    """Verify TAG_SCHEME has all expected fields."""
    from app import TAG_SCHEME

    print("\n" + "="*70)
    print("TAG_SCHEME Verification")
    print("="*70)

    # Check new tags exist
    assert "disc" in TAG_SCHEME, "disc tag should be in TAG_SCHEME"
    assert "work" in TAG_SCHEME, "work tag should be in TAG_SCHEME"

    # Check they have all required fields
    for tag in ["disc", "work"]:
        config = TAG_SCHEME[tag]
        assert "display_name" in config, f"{tag} should have display_name"
        assert "flac" in config, f"{tag} should have flac mapping"
        assert "mp3" in config, f"{tag} should have mp3 mapping"
        assert "cue" in config, f"{tag} should have cue mapping"

        print(f"\n{tag.upper()}:")
        print(f"  Display: {config['display_name']}")
        print(f"  FLAC: {config['flac']}")
        print(f"  MP3: {config['mp3']}")
        print(f"  CUE: {config['cue']}")

    # Verify CUE_MAP is gone
    try:
        from app import CUE_MAP
        print("\n⚠️  WARNING: CUE_MAP still exists (should be removed)")
    except ImportError:
        print("\n✅ CUE_MAP successfully removed (unified into TAG_SCHEME)")

    print("="*70)


if __name__ == '__main__':
    test_tag_scheme_completeness()
    test_cue_with_new_tags()
