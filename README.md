# RAG Pipeline

An automated knowledge ingestion pipeline that retrieves support articles, converts them to Markdown, and incrementally synchronizes them with Gemini File Search for a customer-support assistant.

## Setup

Requirements: Python 3.13, Git, Docker, and a Gemini API key.

```bash
python -m venv .venv
```

Activate the virtual environment:

- Windows PowerShell: `.\.venv\Scripts\Activate.ps1`
- Windows Git Bash: `source .venv/Scripts/activate`
- Linux/macOS: `source .venv/bin/activate`

```bash
pip install -r requirements.txt
cp .env.sample .env
```

Set `GEMINI_API_KEY`, `GEMINI_MODEL`, and `GEMINI_EMBEDDING_MODEL` in `.env`.

Create a File Search store once:

```bash
python scripts/create_store.py
```

Copy the returned store name into `GEMINI_FILE_SEARCH_ID` in `.env`.

## Run Locally

```bash
python main.py             # Scrape, convert, and synchronize articles
python -m src.uploader     # Synchronize existing Markdown files
python -m src.assistant    # Ask a support question
```

Articles are retrieved through the Zendesk API, cleaned, and saved as `data/articles/<article_id>.md`, preserving headings, links, lists, code blocks, and original article URLs.

## Chunking Strategy

Gemini File Search uses whitespace-based chunking with a maximum of **500 words per chunk** and **100 overlapping words**. Overlap preserves context across chunk boundaries while smaller chunks improve retrieval precision.

The uploader uses three concurrent workers. Chunk counts are estimated locally from word counts and overlap.

## Incremental Synchronization

SHA-256 hashes are calculated from Markdown content and stored in Gemini document metadata.

- **Added:** Upload new articles.
- **Updated:** Upload changed articles and remove previous versions after successful indexing.
- **Skipped:** Leave unchanged articles untouched.

Each run logs added, updated, skipped, and failed articles, along with estimated chunks.

## Daily Deployment

The [CircleCI workflow](.circleci/config.yml) builds the Docker image and runs `main.py` once per scheduled trigger on `main`. The daily target is **20:00 UTC+7** (13:00 UTC).

In CircleCI Project Settings, add `GEMINI_API_KEY` and `GEMINI_FILE_SEARCH_ID` as environment variables. Set the `daily-sync` trigger to run once at 13:00 UTC every day on `main`.

Open [CircleCI pipeline history](https://app.circleci.com/pipelines/github/Hayzen2/RAG-PIPELINE-TEST) and select **daily-sync → synchronize → Sync changed articles to Gemini File Search** for the job logs.

## Assistant Demo

Tested in Google AI Studio Build using the Gemini File Search
store populated by the Python ingestion pipeline.

![Assistant response with citations](docs/assistant-screenshot.png)

## Docker

```bash
docker build -t rag-pipeline .
docker run --rm --env-file .env rag-pipeline
```

The container executes the pipeline once and exits.

## Testing and Code Quality

```bash
python -m pytest -v
ruff check .
ruff format --check .
```

## References

- [Zendesk Help Center API](https://developer.zendesk.com/api-reference/help_center/help-center-api/articles/)
- [Gemini File Search](https://ai.google.dev/gemini-api/docs/file-search)
- [Gemini File Search Documents](https://ai.google.dev/api/file-search/documents)
