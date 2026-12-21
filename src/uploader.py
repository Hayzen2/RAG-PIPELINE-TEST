import argparse
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import hashlib
from collections import defaultdict
from google.genai import types
from dotenv import load_dotenv
from google import genai

MAX_WORKERS = 3
ARTICLES_DIR = Path("data/articles")
CHUNK_SIZE = 500  # Maxium words per chunk
CHUNK_OVERLAP = 100  # Maximum overlapping words between chunks
POLL_TIME = 3  # Polling interval in seconds
TIMEOUT = 180  # 180 seconds from now (3 minutes)


def calculate_hash(path: Path) -> str:
    """Generate a SHA-256 hash of the Markdown file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get_document_hash(document: types.Document) -> str | None:
    """Retrieve the content hash stored in Gemini."""
    for metadata in document.custom_metadata or []:
        if metadata.key == "content_hash":
            return metadata.string_value

    return None

def estimate_chunks(file_path: Path) -> int:
    """
    Estimate the number of chunks for a given file based on word count.
    Each chunk will have a maximum of CHUNK_SIZE words, with an overlap of CHUNK_OVERLAP words.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File {file_path} does not exist.")

    text = file_path.read_text(encoding="utf-8")
    word_count = len(text.split())

    if word_count == 0:
        return 0  # No chunks for empty files

    if word_count <= CHUNK_SIZE:
        return 1

    return 1 + math.ceil((word_count - CHUNK_SIZE) / (CHUNK_SIZE - CHUNK_OVERLAP))


def upload_articles(client, store_name: str, path: Path):
    """
    Upload markdown files to the Gemini API file search store in chunks.
    Each chunk will have a specified size and overlap with the previous chunk.
    References:
    1. https://aistudio.google.com/docs/file-search#upload
    2. https://aistudio.google.com/docs/file-search#chunking-configuration
    """
    operation = client.file_search_stores.upload_to_file_search_store(
        file=path,
        file_search_store_name=store_name,
        config={
            "custom_metadata": [
                {"key": "article_id", "string_value": path.stem},
                {"key": "content_hash", "string_value": calculate_hash(path)},
            ],
            "display_name": path.name,
            "mime_type": "text/markdown",
            "chunking_config": {
                "white_space_config": {
                    "max_tokens_per_chunk": CHUNK_SIZE,
                    "max_overlap_tokens": CHUNK_OVERLAP,
                }
            },
        },
    )

    # Monotonic time measures elapsed time reliably, unaffected by changes to the system clock
    deadline = time.monotonic() + TIMEOUT
    while not operation.done:
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Indexing operation timed out for {path.name}.")
        time.sleep(POLL_TIME)  # Check operation status every 3 seconds
        operation = client.operations.get(operation)

    if operation.error:
        message = operation.error.get("message", operation.error)
        raise RuntimeError(f"Upload failed for {path.name}: {message}")

    if not operation.response:
        raise RuntimeError(
            f"Upload failed: No response received from the operation for {path.name}."
        )

    # Return the document name from the operation response
    return operation.response.document_name


def process_article(
    api_key: str,
    store_name: str,
    path: Path,
    previous: list[types.Document],
) -> tuple[str, int]:
    """ Process a single article and upload it to the Gemini API file search store. """
    content_hash = calculate_hash(path)

    # Avoid duplicate uploads while indexing is still in progress.
    if any(doc.state == "STATE_PENDING" for doc in previous):
        raise RuntimeError(f"Indexing is still pending: {path.name}")

    # Find a matching document by comparing the content hash with existing documents
    matching = next(
        (
            doc
            for doc in previous
            if doc.state == "STATE_ACTIVE"
            and get_document_hash(doc) == content_hash
        ),
        None,
    )

    with genai.Client(api_key=api_key) as client:
        # If a matching document is found, skip the upload; otherwise, upload the article.
        if matching:
            document_name = matching.name
            status = "skipped"
            chunks = 0
        else:
            chunks = estimate_chunks(path)
            document_name = upload_articles(client, store_name, path)

            if not document_name:
                raise RuntimeError(f"Missing document name: {path.name}")

            document = client.file_search_stores.documents.get(
                name=document_name
            )

            if document.state != "STATE_ACTIVE":
                raise RuntimeError(f"Document is not active: {path.name}")

            status = "updated" if previous else "added"

            print(f"Indexed {path.name}: {chunks} estimated chunks")

        if not document_name:
            raise RuntimeError(f"Missing document name: {path.name}")

        # Remove outdated versions only after confirming an active document
        for doc in previous:
            if doc.name and doc.name != document_name:
                client.file_search_stores.documents.delete(
                    name=doc.name,
                    config={"force": True},
                )

    return status, chunks

def sync_articles(files: list[Path]) -> None:
    """ 
    Synchronize a list of Markdown files with old and new documents
    in the Gemini API file search store.
    """
    load_dotenv()

    api_key = os.environ["GEMINI_API_KEY"]
    store_name = os.environ["GEMINI_FILE_SEARCH_ID"]

    if not files:
        raise RuntimeError("No Markdown files found.")

    existing = defaultdict(list)

    with genai.Client(api_key=api_key) as client:
        for doc in client.file_search_stores.documents.list(
            parent=store_name
        ):
            existing[doc.display_name].append(doc)

    counts = {
        "added": 0,
        "updated": 0,
        "skipped": 0,
    }

    failed = 0
    total_chunks = 0

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(
                process_article,
                api_key,
                store_name,
                path,
                existing.get(path.name, []),
            ): path
            for path in files
        }

        for index, future in enumerate(as_completed(futures), start=1):
            path = futures[future]

            try:
                status, chunks = future.result()

                counts[status] += 1
                total_chunks += chunks

                print(
                    f"[{index}/{len(files)}] "
                    f"{status.capitalize()}: {path.name}",
                    flush=True,
                )

            except Exception as error:  # noqa: BLE001
                failed += 1
                print(f"Failed {path.name}: {error}", flush=True)

    print("\n--- Synchronization Summary ---")
    print(f"Added: {counts['added']}")
    print(f"Updated: {counts['updated']}")
    print(f"Skipped: {counts['skipped']}")
    print(f"Failed: {failed}")
    print(f"Estimated new chunks: {total_chunks}")

    if failed:
        raise RuntimeError(f"{failed} articles failed to synchronize.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()

    files = (
        [args.file]
        if args.file
        else sorted(ARTICLES_DIR.glob("*.md"))
    )

    sync_articles(files)


if __name__ == "__main__":
    main()
