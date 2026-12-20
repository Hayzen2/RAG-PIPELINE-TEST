from pathlib import Path

from src.converter import convert_html_to_markdown
from src.scraper import fetch_articles

OUTPUT_DIR = Path("data/articles")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def main():
    articles = fetch_articles()
    saved = 0

    for article in articles:
        markdown_content = convert_html_to_markdown(article)
        article_id = article.get("id")
        if article_id:
            output_file = OUTPUT_DIR / f"{article_id}.md"
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(markdown_content)
            saved += 1
            print(f"Saved article {article_id} to {output_file}")

    print(f"Total articles saved: {saved}")
    if saved < 30:
        print("Warning: Less than 30 articles were saved.")


if __name__ == "__main__":
    main()
