# RAG Pipeline

An automated knowledge ingestion pipeline that retrieves
support articles, converts them into Markdown, and
synchronizes them with an AI-powered knowledge base.

## Prerequisites

- Python 3.13
- Git

## Setup

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the virtual environment:

- Windows PowerShell: `.\.venv\Scripts\Activate.ps1`
- Windows Git Bash: `source .venv/Scripts/activate`
- Linux/macOS: `source .venv/bin/activate`

Install production dependencies:

```bash
pip install -r requirements.txt
```

For development, testing, and linting:

```bash
pip install -r requirements-dev.txt
```

## Run Locally

```bash
python main.py
```

The pipeline retrieves support articles through the
Zendesk Help Center API, follows pagination, cleans
unnecessary HTML elements, and converts each article
into Markdown.

Generated files are saved as `data/articles/<article_id>.md`.

Each document includes its original article URL for
citations. Headings, hyperlinks, lists, images, and
code blocks are preserved during conversion.

## Testing and Code Quality

Run all checks:

```bash
ruff check . && ruff format --check . && python -m pytest -v
```

Automatically fix linting and formatting:

```bash
ruff check . --fix && ruff format .
```

## References

- [Zendesk Help Center API](https://developer.zendesk.com/api-reference/help_center/help-center-api/articles/#list-articles-by-locale)
- [BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/)
- [Markdownify](https://github.com/matthewwithanm/python-markdownify)

## Progress

- [x] Article ingestion and pagination
- [x] HTML cleaning and Markdown conversion
- [x] Markdown conversion tests
- [ ] AI assistant and vector-store integration
- [ ] Incremental synchronization
- [ ] Docker and scheduled deployment