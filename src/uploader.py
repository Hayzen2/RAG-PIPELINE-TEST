import argparse
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from dotenv import load_dotenv
from google import genai

MAX_WORKERS = 3
ARTICLES_DIR = Path("data/articles")
CHUNK_SIZE = 500  # Maxium words per chunk
CHUNK_OVERLAP = 100  # Maximum overlapping words between chunks
POLL_TIME = 3  # Polling interval in seconds
TIMEOUT = 180  # 180 seconds from now (3 minutes)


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


def process_article(api_key: str, store_name: str, path: Path):
    """Upload and estimate chunks for one article."""

    chunks = estimate_chunks(path)

    with genai.Client(api_key=api_key) as client:
        document_name = upload_articles(client, store_name, path)

    return document_name, chunks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()

    load_dotenv()
    api_key = str(os.getenv("GEMINI_API_KEY"))
    store_name = str(os.getenv("GEMINI_FILE_SEARCH_ID"))

    client = genai.Client(api_key=api_key)

    files = [args.file] if args.file else sorted(ARTICLES_DIR.glob("*.md"))

    if not files:
        raise RuntimeError("No Markdown files found.")

    existing = {
        doc.display_name: doc
        for doc in client.file_search_stores.documents.list(parent=store_name)
    }

    uploaded = 0
    skipped = 0
    failed = 0
    total_chunks = 0
    pending_files = []

    # Exclude documents that are already indexed
    for path in files:
        if path.name in existing:
            if existing[path.name].state != "STATE_ACTIVE":
                raise RuntimeError(f"Existing document is not active: {path.name}")

            skipped += 1
            print(f"Skipped: {path.name}")
            continue

        pending_files.append(path)

    # Process multiple articles concurrently
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(process_article, api_key, store_name, path): path
            for path in pending_files
        }

        for index, future in enumerate(as_completed(futures), start=1):
            path = futures[future]

            try:
                document_name, chunks = future.result()

                uploaded += 1
                total_chunks += chunks

                print(
                    f"[{index}/{len(pending_files)}] "
                    f"Indexed {path.name}: "
                    f"{chunks} estimated chunks, "
                    f"document={document_name}",
                    flush=True,
                )

            # Record individual upload failures without interrupting other uploads.
            except Exception as error:  # noqa: BLE001
                failed += 1

                print(
                    f"[{index}/{len(pending_files)}] Failed {path.name}: {error}",
                    flush=True,
                )

    store = client.file_search_stores.get(name=store_name)

    print(f"Uploaded: {uploaded}")
    print(f"Skipped: {skipped}")
    print(f"Estimated new chunks: {total_chunks}")
    print(f"Active documents: {store.active_documents_count}")
    print(f"Failed documents: {store.failed_documents_count}")
    print(f"Failed uploads: {failed}")

    if failed > 0:
        raise RuntimeError(f"{failed} articles failed to index.")


if __name__ == "__main__":
    main()
