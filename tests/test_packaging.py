"""Where the app keeps its data and finds its files, from source and when installed."""
from pathlib import Path

import main


def test_source_run_keeps_data_in_the_project_folder():
    assert main.data_dir(frozen=False) == main.PROJECT_DIR


def test_installed_app_keeps_data_in_local_app_data(tmp_path):
    folder = main.data_dir(frozen=True, environ={"LOCALAPPDATA": str(tmp_path)})
    assert folder == tmp_path / "CPU Scheduling Simulator"


def test_installed_app_without_localappdata_uses_the_home_folder():
    folder = main.data_dir(frozen=True, environ={})
    assert folder == Path.home() / "AppData" / "Local" / "CPU Scheduling Simulator"


def test_google_client_from_source_is_next_to_the_settings(tmp_path):
    settings = tmp_path / "settings.json"
    path = main.google_client_path(settings, frozen=False, bundle_dir=tmp_path / "bundle")
    assert path == tmp_path / "config" / "google_oauth_client.json"  # even when missing


def test_installed_app_falls_back_to_the_shipped_google_client(tmp_path):
    settings = tmp_path / "data" / "settings.json"
    bundle = tmp_path / "bundle"
    path = main.google_client_path(settings, frozen=True, bundle_dir=bundle)
    assert path == bundle / "config" / "google_oauth_client.json"


def test_installed_app_prefers_a_google_client_in_its_data_folder(tmp_path):
    settings = tmp_path / "data" / "settings.json"
    own = tmp_path / "data" / "config" / "google_oauth_client.json"
    own.parent.mkdir(parents=True)
    own.write_text("{}", encoding="utf-8")
    assert main.google_client_path(settings, frozen=True, bundle_dir=tmp_path / "b") == own


def test_source_run_paths_are_unchanged():
    assert not main.FROZEN
    assert main.DB_PATH == main.PROJECT_DIR / "cpu_scheduler.db"
    assert main.SETTINGS_PATH == main.PROJECT_DIR / "settings.json"
    assert main.MANUAL_PATH == main.PROJECT_DIR / "docs" / "User_Manual.pdf"
