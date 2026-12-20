# RAG Pipeline

An automated knowledge ingestion pipeline that retrieves support articles, converts them to Markdown, and indexes them in Gemini File Search for a customer-support assistant.

## Setup

Requirements: Python 3.13, Git, and a Gemini API key.

```bash
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.\.venv\Scripts\Activate.ps1`
- Windows Git Bash: `source .venv/Scripts/activate`
- Linux/macOS: `source .venv/bin/activate`

```bash
pip install -r requirements.txt
cp .env.sample .env
```

Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`. Create a File Search store once:

```bash
python scripts/create_store.py
```

Copy the returned store name into `GEMINI_FILE_SEARCH_ID` in `.env`. Keep `.env` out of Git.

## Run Locally

```bash
python main.py             # Retrieve and convert articles
python -m src.uploader     # Upload and index Markdown files via API
python -m src.assistant    # Ask a support question
```

The scraper follows Zendesk API pagination, removes unnecessary HTML, and preserves headings, links, lists, images, and code blocks. Articles are saved as `data/articles/<article_id>.md` with their original URLs for citations.

## Chunking Strategy

Gemini File Search uses whitespace-based chunking with a maximum of **500 words per chunk** and **100 overlapping words** between adjacent chunks. Overlap preserves context across chunk boundaries, while smaller chunks help retrieve relevant sections rather than entire articles.

The uploader processes files concurrently using three workers, skips existing active documents, and logs uploaded files, skipped files, and estimated chunks. Chunk counts are estimated locally from word counts and overlap, not measured by the embedding service.

## Testing and Code Quality

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check . && python -m pytest -v
```

## Progress

- [x] Article scraping and Markdown conversion
- [x] Gemini File Search API integration and assistant
- [ ] Incremental synchronization and daily Docker deployment
- [ ] Daily job logs link
- [ ] AI Studio screenshot (sample: “How do I add a YouTube video?”)

## References

[Zendesk Help Center API](https://developer.zendesk.com/api-reference/help_center/help-center-api/articles/) · [Gemini File Search](https://ai.google.dev/gemini-api/docs/file-search) · [BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/) · [Markdownify](https://github.com/matthewwithanm/python-markdownify)
