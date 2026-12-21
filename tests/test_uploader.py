"""Offline tests for chunk estimates, Gemini polling and concurrent uploads."""

import hashlib
import sys
from threading import Barrier, get_ident
from unittest.mock import MagicMock, Mock

import pytest
from google.genai import types

from src import uploader

STORE = "fileSearchStores/test-store"
DOCUMENT = f"{STORE}/documents/test-article"
KEY = "fake-test-key"


@pytest.fixture
def article(tmp_path):
    path = tmp_path / "123.md"
    path.write_text("# Getting started\n\nOpen the app.", encoding="utf-8")
    return path


def operation(**fields):
    # done/error live on the SDK's non-pydantic Operation base, so build via
    # model_validate to keep type checkers happy.
    return types.UploadToFileSearchStoreOperation.model_validate(fields)


@pytest.fixture
def clock(monkeypatch):
    fake = Mock()
    fake.monotonic.return_value = 0
    monkeypatch.setattr(uploader, "time", fake)
    return fake


@pytest.fixture
def client(monkeypatch, clock):
    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.file_search_stores.documents.list.return_value = []
    fake.file_search_stores.documents.get.return_value = types.Document(
        name=DOCUMENT, state=types.DocumentState.STATE_ACTIVE
    )
    monkeypatch.setattr(uploader.genai, "Client", Mock(return_value=fake))
    monkeypatch.setattr(uploader, "load_dotenv", Mock())
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setenv("GEMINI_FILE_SEARCH_ID", STORE)
    return fake


@pytest.mark.parametrize(
    ("words", "expected"),
    [(0, 0), (1, 1), (500, 1), (501, 2), (900, 2), (901, 3)],
)
def test_chunk_boundaries(article, words, expected):
    # The first chunk fits 500 words. Each subsequent chunk adds 400.
    article.write_text("tiếng\t\n" * words, encoding="utf-8")
    assert uploader.estimate_chunks(article) == expected


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        uploader.estimate_chunks(tmp_path / "missing.md")


def test_worker_polls_and_returns_status_and_estimate(client, article):
    upload = client.file_search_stores.upload_to_file_search_store
    pending = operation(done=None)
    upload.return_value = pending
    client.operations.get.return_value = operation(
        done=True,
        response=types.UploadToFileSearchStoreResponse(document_name=DOCUMENT),
    )

    assert uploader.process_article(KEY, STORE, article, []) == ("added", 1)
    client.operations.get.assert_called_once_with(pending)
    upload.assert_called_once()
    request = upload.call_args.kwargs
    assert str(request["file"]) == str(article)
    assert request["file_search_store_name"] == STORE
    # Ask the installed SDK to validate the nested config without sending a request.
    config = types.UploadToFileSearchStoreConfig.model_validate(request["config"])
    assert config.display_name == article.name
    assert config.mime_type == "text/markdown"
    assert config.custom_metadata is not None
    assert {item.key: item.string_value for item in config.custom_metadata} == {
        "article_id": article.stem,
        "content_hash": hashlib.sha256(article.read_bytes()).hexdigest(),
    }
    client.file_search_stores.documents.get.assert_called_once_with(name=DOCUMENT)
    assert config.chunking_config is not None
    chunking = config.chunking_config.white_space_config
    assert chunking is not None
    assert chunking.max_tokens_per_chunk == 500
    assert chunking.max_overlap_tokens == 100


def test_worker_reports_gemini_error(client, article):
    client.file_search_stores.upload_to_file_search_store.return_value = operation(
        done=True, error={"code": 3, "message": "Unsupported file"}
    )
    with pytest.raises(RuntimeError, match="Unsupported file"):
        uploader.process_article(KEY, STORE, article, [])


def test_worker_rejects_missing_response(client, article):
    client.file_search_stores.upload_to_file_search_store.return_value = operation(
        done=True
    )
    client.operations.get.return_value = operation(done=True)
    with pytest.raises(RuntimeError, match="123.md"):
        uploader.process_article(KEY, STORE, article, [])


def test_timeout_stops_polling(client, clock, article):
    client.file_search_stores.upload_to_file_search_store.return_value = operation(
        done=False
    )
    clock.monotonic.side_effect = [0, 181]
    with pytest.raises(TimeoutError, match="123.md"):
        uploader.process_article(KEY, STORE, article, [])
    client.operations.get.assert_not_called()


@pytest.fixture
def cli(client, tmp_path, monkeypatch):
    monkeypatch.setattr(uploader, "ARTICLES_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["uploader"])
    worker = Mock(return_value=("added", 1))
    monkeypatch.setattr(uploader, "process_article", worker)
    return worker


def test_no_files(cli):
    with pytest.raises(RuntimeError, match="No Markdown files"):
        uploader.main()
    cli.assert_not_called()


def test_file_argument_only_uploads_selected_file(cli, article, tmp_path, monkeypatch):
    (tmp_path / "other.md").write_text("Another article", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["uploader", "--file", str(article)])
    uploader.main()
    cli.assert_called_once_with(KEY, STORE, article, [])


def test_unchanged_active_document_is_skipped(client, article, capsys):
    stores = client.file_search_stores
    stores.documents.list.return_value = [
        types.Document(
            name=DOCUMENT,
            display_name=article.name,
            state=types.DocumentState.STATE_ACTIVE,
            custom_metadata=[
                types.CustomMetadata(
                    key="content_hash", string_value=uploader.calculate_hash(article)
                )
            ],
        )
    ]
    uploader.sync_articles([article])
    stores.documents.list.assert_called_once_with(parent=STORE)
    stores.upload_to_file_search_store.assert_not_called()
    stores.documents.delete.assert_not_called()
    assert "Skipped: 1" in capsys.readouterr().out.splitlines()


def test_pending_document_is_not_duplicated(client, article):
    pending = types.Document(state=types.DocumentState.STATE_PENDING)
    with pytest.raises(RuntimeError, match="pending: 123.md"):
        uploader.process_article(KEY, STORE, article, [pending])
    client.file_search_stores.upload_to_file_search_store.assert_not_called()
    client.file_search_stores.documents.delete.assert_not_called()


@pytest.mark.parametrize(
    "state", [types.DocumentState.STATE_ACTIVE, types.DocumentState.STATE_FAILED]
)
def test_replaces_outdated_or_failed_document(client, article, state):
    previous = types.Document(
        name=f"{STORE}/documents/old",
        state=state,
        custom_metadata=[types.CustomMetadata(key="content_hash", string_value="old")],
    )
    stores = client.file_search_stores
    stores.upload_to_file_search_store.return_value = operation(
        done=True,
        response=types.UploadToFileSearchStoreResponse(document_name=DOCUMENT),
    )
    assert uploader.process_article(KEY, STORE, article, [previous]) == ("updated", 1)
    stores.documents.delete.assert_called_once_with(
        name=previous.name, config={"force": True}
    )


def test_keeps_previous_document_if_replacement_is_inactive(client, article):
    previous = types.Document(
        name=f"{STORE}/documents/old", state=types.DocumentState.STATE_ACTIVE
    )
    stores = client.file_search_stores
    stores.upload_to_file_search_store.return_value = operation(
        done=True,
        response=types.UploadToFileSearchStoreResponse(document_name=DOCUMENT),
    )
    stores.documents.get.return_value = types.Document(
        state=types.DocumentState.STATE_FAILED
    )
    with pytest.raises(RuntimeError, match="not active"):
        uploader.process_article(KEY, STORE, article, [previous])
    stores.documents.delete.assert_not_called()


def test_two_uploads_can_run_together(cli, article, tmp_path, monkeypatch, capsys):
    (tmp_path / "456.md").write_text("Second article", encoding="utf-8")
    (tmp_path / "ignore.txt").write_text("Ignore me", encoding="utf-8")
    monkeypatch.setattr(uploader, "MAX_WORKERS", 2)
    # Both workers must start before either finishes. No timing benchmark needed.
    both_started = Barrier(2, timeout=5)
    threads = {}

    def upload(_api_key, _store_name, path, _previous):
        threads[path.name] = get_ident()
        both_started.wait()
        return "added", 2

    cli.side_effect = upload
    uploader.main()
    assert set(threads) == {article.name, "456.md"}
    assert len(set(threads.values())) == 2
    lines = capsys.readouterr().out.splitlines()
    assert "Added: 2" in lines
    assert "Estimated new chunks: 4" in lines


def test_failed_upload_does_not_hide_successful_upload(cli, article, tmp_path, capsys):
    (tmp_path / "456.md").write_text("Second article", encoding="utf-8")

    def upload(_api_key, _store_name, path, _previous):
        if path == article:
            raise TimeoutError("Indexing timed out")
        return "added", 3

    cli.side_effect = upload
    with pytest.raises(RuntimeError, match="failed"):
        uploader.main()
    lines = capsys.readouterr().out.splitlines()
    assert "Added: 1" in lines
    assert "Failed: 1" in lines
    assert "Estimated new chunks: 3" in lines
    assert any(article.name in line and "timed out" in line for line in lines)
