from urllib.parse import urljoin

from bs4 import BeautifulSoup
from markdownify import markdownify


def clean_html(html_content, article_url):
    """
    Cleans the HTML content by removing unnecessary tags and formatting.
    """

    soup = BeautifulSoup(html_content, "html.parser")
    # Remove script and style elements
    for script_or_style in soup.select(
        "script, style, nav, form, .advertisement, .ads"
    ):
        script_or_style.decompose()

    for link in soup.find_all("a", href=True):
        href = str(link["href"])
        # If the link is not an anchor link, convert it to an absolute URL
        if not href.startswith("#"):
            link["href"] = urljoin(article_url, href)

    # Convert relative image URLs to absolute URLs
    for image in soup.find_all("img", src=True):
        image["src"] = urljoin(article_url, str(image["src"]))

    return str(soup)


def convert_html_to_markdown(article) -> str:
    """
    Converts HTML content to Markdown format.
    """
    title = article.get("title", "")
    url = article.get("html_url", "")

    cleaned_html = clean_html(article.get("body", ""), url)

    content = markdownify(cleaned_html, heading_style="ATX", bullets="-").strip()

    return f"# {title}\n\nArticle URL: {url}\n\n{content}"
