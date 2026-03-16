import os
from unittest.mock import MagicMock, patch

import pytest

from app import (
    AppConfig,
    _score_track_lists,
    app,
    build_album_info_from_tracks,
    build_artwork_candidates,
    build_fuzzy_search_expression,
    get_phys_path,
    load_config,
    mympd_request,
    update_file_tags,
    write_to_audio,
)


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


class TestMyMPDRequest:
    @patch("app.requests.post")
    def test_successful_request(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"result": {"data": []}}
        mock_post.return_value = mock_response

        result = mympd_request("MYMPD_API_DATABASE_ALBUM_LIST", {})

        assert result == {"result": {"data": []}}
        mock_post.assert_called_once()

    @patch("app.requests.post")
    def test_api_error_is_returned(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"error": {"message": "Invalid params"}}
        mock_post.return_value = mock_response

        result = mympd_request("MYMPD_API_DATABASE_ALBUM_LIST", {})

        assert result == {"error": {"message": "Invalid params"}}

    @patch("app.requests.post")
    def test_request_exception_is_wrapped(self, mock_post):
        mock_post.side_effect = Exception("Connection error")

        result = mympd_request("MYMPD_API_DATABASE_ALBUM_LIST", {})

        assert result == {"error": "Connection error"}


class TestConfig:
    def test_load_config_reads_environment(self, monkeypatch):
        monkeypatch.setenv("MYMPD_API_URL", "http://localhost:8081/api/default")
        monkeypatch.setenv("MUSIC_BASE_PATH", "/tmp")
        monkeypatch.setenv("PORT", "5555")
        monkeypatch.setenv("FLASK_SECRET_KEY", "secret")
        monkeypatch.setenv("FLASK_DEBUG", "1")

        config, warnings = load_config()

        assert isinstance(config, AppConfig)
        assert config.mympd_api_url == "http://localhost:8081/api/default"
        assert config.music_base_path == "/tmp"
        assert config.web_port == 5555
        assert config.debug_mode is True
        assert warnings == []

    def test_load_config_rejects_invalid_values(self, monkeypatch):
        monkeypatch.setenv("MYMPD_API_URL", "not-a-url")
        monkeypatch.setenv("MUSIC_BASE_PATH", "relative/path")
        monkeypatch.setenv("PORT", "bad")

        with pytest.raises(SystemExit):
            load_config()


class TestGetPhysPath:
    def test_normal_uri(self):
        assert get_phys_path("Artist/Album/track.flac") == (
            "/Volumes/Multimedia/Music/clean/Artist/Album/track.flac"
        )

    def test_cue_uri(self):
        assert get_phys_path("Artist/Album/disc.cue/track 1") == (
            "/Volumes/Multimedia/Music/clean/Artist/Album/disc.cue"
        )

    def test_fuzzy_search_expression_matches_mympd_shape(self):
        assert build_fuzzy_search_expression("Advent", "Artist") == (
            '((Album =~ "Advent") AND (AlbumArtist =~ "Artist"))'
        )


class TestAlbumInfo:
    def test_prefers_common_values_only_when_all_tracks_match(self):
        tracks = [
            {"Album": "Album", "AlbumArtist": "Artist", "Genre": "Classical", "Disc": "1"},
            {"Album": "Album", "AlbumArtist": "Artist", "Genre": "Classical", "Disc": "2"},
            {"Album": "Album", "AlbumArtist": "Artist", "Genre": "Opera", "Disc": "3"},
        ]

        info = build_album_info_from_tracks(tracks, prefer_common=True)

        assert info["album"] == "Album"
        assert info["albumartist"] == "Artist"
        assert info["genre"] == "Classical"


class TestArtworkScoring:
    def test_track_list_bonus_rewards_strong_match(self):
        bonus, matched, note = _score_track_lists(
            ["Kyrie", "Gloria", "Credo"],
            ["Kyrie", "Gloria", "Credo"],
        )

        assert bonus >= 40
        assert matched == 3
        assert "3/3" in note

    @patch("app._fetch_mb_candidates", return_value=[])
    @patch("app._fetch_itunes_candidates")
    @patch("app._fetch_deezer_candidates", return_value=[])
    @patch("app._fetch_lastfm_candidates", return_value=[])
    @patch("app._fetch_discogs_candidates", return_value=[])
    @patch("app._fetch_spotify_candidates", return_value=[])
    def test_build_artwork_candidates_uses_track_evidence_in_sorting(
        self,
        _mock_spotify,
        _mock_discogs,
        _mock_lastfm,
        _mock_deezer,
        mock_itunes,
        _mock_mb,
    ):
        mock_itunes.return_value = [
            {
                "source": "iTunes",
                "release_id": "",
                "releasegroup_id": "",
                "title": "Album",
                "artist_credit": "Artist",
                "date": "2024",
                "label": "",
                "country": "",
                "status": "",
                "thumb_url": "a",
                "image_url": "a-full",
                "image_comment": "",
                "score": 90,
                "has_art": True,
                "track_match_count": 3,
                "track_match_total": 3,
                "track_match_note": "3/3 local track titles matched",
            },
            {
                "source": "iTunes",
                "release_id": "",
                "releasegroup_id": "",
                "title": "Album (Deluxe)",
                "artist_credit": "Artist",
                "date": "2024",
                "label": "",
                "country": "",
                "status": "",
                "thumb_url": "b",
                "image_url": "b-full",
                "image_comment": "",
                "score": 70,
                "has_art": True,
                "track_match_count": 0,
                "track_match_total": 3,
                "track_match_note": "",
            },
        ]

        candidates, errors = build_artwork_candidates(
            {
                "album": "Album",
                "albumartist": "Artist",
                "track_titles": ["Kyrie", "Gloria", "Credo"],
            },
            "/tmp",
        )

        assert errors == {}
        assert candidates[0]["track_match_count"] == 3
        assert candidates[0]["score"] > candidates[1]["score"]


class TestUpdateFileTags:
    def test_nonexistent_file(self):
        assert update_file_tags("/nonexistent/path.cue", {"album": "Test"}) is False

    @patch("app.write_to_cue", return_value=(True, "ok"))
    @patch("os.path.exists", return_value=True)
    def test_delegates_cue_updates(self, _mock_exists, mock_write_to_cue):
        assert update_file_tags("/tmp/test.cue", {"album": "Test"}) is True
        mock_write_to_cue.assert_called_once_with("/tmp/test.cue", {"album": "Test"})

    @patch("app.write_to_audio", return_value=(True, "ok"))
    @patch("os.path.exists", return_value=True)
    def test_delegates_audio_updates(self, _mock_exists, mock_write_to_audio):
        assert update_file_tags("/tmp/test.flac", {"album": "Test"}) is True
        mock_write_to_audio.assert_called_once_with("/tmp/test.flac", {"album": "Test"})

    @patch("app.MP4")
    def test_write_to_audio_supports_mp4(self, mock_mp4):
        audio = MagicMock()
        mock_mp4.return_value = audio

        ok, detail = write_to_audio(
            "/tmp/test.m4a",
            {
                "album": "Album",
                "albumartist": "Artist",
                "disc": "2/3",
                "label": "Label",
            },
        )

        assert ok is True
        assert "album" in detail
        written = {call.args[0]: call.args[1] for call in audio.__setitem__.call_args_list}
        assert written["\xa9alb"] == ["Album"]
        assert written["aART"] == ["Artist"]
        assert written["disk"] == [(2, 0)]
        assert "----:com.apple.iTunes:LABEL" in written
        audio.save.assert_called_once()


class TestRoutes:
    def test_index_no_params(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert b"Path Health" in response.data

    @patch("app.mympd_request")
    def test_missing_artwork_fallback_accepts_lowercase_uri(self, mock_request, client):
        mock_request.side_effect = [
            {
                "result": {
                    "data": [
                        {
                            "Album": "Album",
                            "AlbumArtist": "Artist",
                            "Date": "2024",
                            "uri": "",
                        }
                    ]
                }
            },
            {"result": {"data": [{"uri": "Artist/Album/file.flac"}]}},
        ]

        with patch("app.existing_artwork_files", return_value=["cover.jpg"]):
            response = client.get("/missing-artwork")

        assert response.status_code == 200
        assert b"All albums have artwork" in response.data
        assert b"Find Artwork" not in response.data

    @patch("app.apply_tags_to_album_uris", return_value=(1, 1))
    @patch("app.mympd_request")
    def test_bulk_update_uses_exact_match_expression(self, mock_request, _mock_apply, client):
        mock_request.return_value = {"result": {"data": [{"Uri": "Artist/Album/file.flac"}]}}

        response = client.post(
            "/update",
            data={
                "bulk": "true",
                "album_artist_pairs[]": ["Best Of||The Band"],
                "album": "Best Of",
            },
        )

        assert response.status_code == 302
        assert mock_request.call_args.args[0] == "MYMPD_API_DATABASE_SEARCH"
        expression = mock_request.call_args.args[1]["expression"]
        assert "==" in expression
        assert "=~" not in expression

    @patch("app.build_artwork_candidates")
    @patch("app.mympd_request")
    def test_find_art_without_local_tracks_still_renders_candidates(
        self, mock_request, mock_candidates, client
    ):
        mock_request.return_value = {"result": {"data": []}}
        mock_candidates.return_value = (
            [
                {
                    "source": "iTunes",
                    "release_id": "",
                    "releasegroup_id": "",
                    "title": "Album",
                    "artist_credit": "Artist",
                    "date": "2024",
                    "label": "",
                    "country": "",
                    "status": "",
                    "thumb_url": "",
                    "image_url": "",
                    "image_comment": "",
                    "score": 80,
                    "has_art": False,
                }
            ],
            {},
        )

        response = client.get("/find-art?album=Album&albumartist=Artist")

        assert response.status_code == 200
        assert b"Artwork Candidates" in response.data
        assert b"No local album folder was resolved." in response.data

    @patch("app.mympd_request")
    def test_edit_mode_shows_album_folder_health(self, mock_request, client):
        mock_request.return_value = {
            "result": {
                "data": [
                    {"Title": "Track 1", "Album": "Album", "AlbumArtist": "Artist", "Uri": "Artist/Album/track.flac"}
                ]
            }
        }

        response = client.get("/?sel_album=Album&sel_artist=Artist")

        assert response.status_code == 200
        assert b"Album Folder" in response.data
