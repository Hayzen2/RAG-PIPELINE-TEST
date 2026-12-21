from pathlib import Path

from src.converter import convert_html_to_markdown
from src.scraper import fetch_articles
from src.uploader import sync_articles

OUTPUT_DIR = Path("data/articles")


def main():
    articles = fetch_articles()

    if len(articles) < 30:
        raise RuntimeError("Fewer than 30 articles were retrieved.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    files = []

    for article in articles:
        article_id = article["id"]
        markdown = convert_html_to_markdown(article)

        path = OUTPUT_DIR / f"{article_id}.md"

        path.write_text(
            markdown,
            encoding="utf-8",
            newline="\n",
        )

        files.append(path)

    print(f"Total articles scraped: {len(files)}")

    sync_articles(sorted(set(files)))


if __name__ == "__main__":
    main()