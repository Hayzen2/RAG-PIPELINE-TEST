import requests

BASE_URL = "https://support.optisigns.com"
API_ENDPOINT = f"{BASE_URL}/api/v2/help_center/en-us/articles.json"


def fetch_articles() -> list[dict]:
    """
    Fetch 100 articles with cursor-based pagination
    References:
    1. https://developer.zendesk.com/api-reference/introduction/pagination/
    2. https://developer.zendesk.com/api-reference/help_center/help-center-api/articles/#list-articles
    """
    articles = []
    url = API_ENDPOINT

    while url:
        response = requests.get(url)
        if response.status_code != 200:
            print(f"Failed to fetch articles: {response.status_code}")
            break

        data = response.json()
        articles.extend(data.get("articles", []))

        # Get the next page URL from the response
        url = data.get("next_page")

    return articles
