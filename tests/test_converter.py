from src.converter import convert_html_to_markdown


def create_article(body: str) -> dict:
    return {
        "id": 123456,
        "title": "Test Article",
        "html_url": "https://example.com/hc/en-us/articles/123456",
        "body": body,
    }


def test_heading_preserved():
    article = create_article("<h2>Installation</h2><h3>Requirements</h3>")

    result = convert_html_to_markdown(article)

    assert "## Installation" in result
    assert "### Requirements" in result


def test_relative_hyperlink_preserved():
    article = create_article('<a href="/hc/en-us/articles/789">Getting Started</a>')

    result = convert_html_to_markdown(article)

    assert "[Getting Started](https://example.com/hc/en-us/articles/789)" in result


def test_absolute_hyperlink_preserved():
    article = create_article('<a href="https://example.org/docs">Documentation</a>')

    result = convert_html_to_markdown(article)

    assert "[Documentation](https://example.org/docs)" in result


def test_anchor_hyperlink_preserved():
    article = create_article('<a href="#installation">Installation</a>')

    result = convert_html_to_markdown(article)

    assert "[Installation](#installation)" in result


def test_code_block_and_indentation_preserved():
    article = create_article(
        "<pre><code>def hello():\n    print('Hello')\n</code></pre>"
    )

    result = convert_html_to_markdown(article)

    assert "```" in result
    assert "def hello():\n    print('Hello')" in result


def test_inline_code_preserved():
    article = create_article("<p>Run <code>npm install</code> to continue.</p>")

    result = convert_html_to_markdown(article)

    assert "`npm install`" in result


def test_ordered_list_preserved():
    article = create_article(
        "<ol><li>Sign in</li><li>Open Apps</li><li>Save changes</li></ol>"
    )

    result = convert_html_to_markdown(article)

    assert "1. Sign in" in result
    assert "2. Open Apps" in result
    assert "3. Save changes" in result


def test_unordered_list_preserved():
    article = create_article("<ul><li>Windows</li><li>Linux</li><li>macOS</li></ul>")

    result = convert_html_to_markdown(article)

    assert "- Windows" in result
    assert "- Linux" in result
    assert "- macOS" in result


def test_unwanted_html_removed():
    article = create_article(
        "<nav>Navigation menu</nav>"
        "<script>alert('hello')</script>"
        "<style>body { color: red; }</style>"
        '<div class="advertisement">Advertisement content</div>'
        '<div class="ads">Promotional content</div>'
        "<form>Sign up form</form>"
        "<p>Important article content</p>"
    )

    result = convert_html_to_markdown(article)

    assert "Navigation menu" not in result
    assert "alert('hello')" not in result
    assert "color: red" not in result
    assert "Advertisement content" not in result
    assert "Promotional content" not in result
    assert "Sign up form" not in result
    assert "Important article content" in result


def test_original_article_url_preserved():
    article = create_article("<p>Article content</p>")

    result = convert_html_to_markdown(article)

    expected = f"Article URL: {article['html_url']}"

    assert expected in result


def test_article_title_preserved():
    article = create_article("<p>Article content</p>")

    result = convert_html_to_markdown(article)

    assert result.startswith("# Test Article")


def test_unicode_characters_preserved():
    article = create_article("<p>Xin chào! Tiếng Việt. 日本語. 中文. 🚀</p>")

    result = convert_html_to_markdown(article)

    assert "Xin chào!" in result
    assert "Tiếng Việt" in result
    assert "日本語" in result
    assert "中文" in result
    assert "🚀" in result


def test_relative_image_url_preserved():
    article = create_article(
        '<img src="/hc/article_attachments/123" alt="Setup screenshot">'
    )

    result = convert_html_to_markdown(article)

    assert (
        "![Setup screenshot](https://example.com/hc/article_attachments/123)" in result
    )
