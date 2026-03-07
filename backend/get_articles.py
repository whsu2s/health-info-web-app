from fastapi import FastAPI, HTTPException
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote
from playwright.sync_api import sync_playwright
from models import summarize_long_text
import csv
import io
import datetime
import time

app = FastAPI(
    title="Article request API",
    description="An API to fetch and parse articles from a website."
)

BASE_URL = "https://www.commonhealth.com.tw/search"
ARTICLE_SELECTORS = [
    "section#main-article",
    '[itemprop="articleBody"]',
    ".content-render-box"
]

'''
def extract_commonhealth_article(url):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            locale="zh-TW",
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )

        page.goto(url, wait_until="domcontentloaded", timeout=3000)

        # Ensure article content exists
        page.wait_for_selector(
            "section#main-article",  # check this selector
            state="attached",
            timeout=3000
        )

        html = page.content()
        browser.close()

    soup = BeautifulSoup(html, "html.parser")

    article = soup.select_one("section#main-article")
    if not article:
        return None

    # Title
    title_tag = article.select_one("h1")
    title = title_tag.get_text(strip=True) if title_tag else ""

    # Paragraphs
    paragraphs = []
    for p in article.select("p"):
        text = p.get_text(strip=True)
        if text:
            paragraphs.append(text)

    content = "\n\n".join(paragraphs)
    #content = summarize_long_text(content)

    return {
        "title": title,
        "content": content
    }
'''

def clean_paragraphs(article):
    paragraphs = []
    for p in article.find_all("p"):
        text = p.get_text(strip=True)

        # 1. Basic length filter
        if len(text) < 20:
            continue

        # 2. Skip cookie / policy / banner text
        if p.has_attr("data-nosnippet"):
            continue

        # 3. Skip disclaimer/footer lines
        bad_phrases = [
            "不代表本社立場",
            "本專欄反映專家意見",
            "延伸閱讀",
            "更多精彩內容",
            "訂閱",
        ]
        if any(bp in text for bp in bad_phrases):
            continue

        paragraphs.append(text)

    return paragraphs


def search_commonhealth(keyword, top_k=3):  # 10 -> select based on title by LLM, most relevant 3 
    url = f"https://www.commonhealth.com.tw/search?keyword={quote(keyword)}&tab=article"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            locale="zh-TW",
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )

        page.goto(url, wait_until="domcontentloaded", timeout=30000)

        # Optional: wait until search results appear: may not find div.searches
        page.wait_for_selector("div.searches", timeout=10000)

        html = page.content()
        browser.close()

    soup = BeautifulSoup(html, "html.parser")

    results = []
    cards = soup.select("div.searches div.card--search")[:top_k]

    for card in cards:
        a = card.select_one("a.card--link")
        if not a:
            continue

        results.append({
            "title": a.select_one(".card__title").get_text(strip=True),
            "url": a["href"]
        })

    return results


def extract_commonhealth_article(url):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(
            locale="zh-TW",
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )

        # Load page
        page.goto(url, wait_until="domcontentloaded", timeout=20000)

        # Wait until ANY valid article container appears
        found = False
        for selector in ARTICLE_SELECTORS:
            try:
                page.wait_for_selector(selector, state="attached", timeout=5000)
                found = True
                break
            except:
                pass

        if not found:
            print(f"⚠️ No article container found (Playwright): {url}")
            browser.close()
            return None

        html = page.content()
        browser.close()

    # -------------------- Parse with BeautifulSoup --------------------

    soup = BeautifulSoup(html, "html.parser")

    # Find article container
    article = None
    for selector in ARTICLE_SELECTORS:
        article = soup.select_one(selector)
        if article:
            break

    if not article:
        print(f"⚠️ No article container found (Soup): {url}")
        return None

    # Title
    title_tag = article.select_one("h1")
    title = title_tag.get_text(strip=True) if title_tag else ""

    # Paragraphs (clean version)
    paragraphs = []
    for p in article.find_all("p"):
        text = p.get_text(strip=True)

        # Skip empty / too short
        if len(text) < 20:
            continue

        # Skip cookie banners / notices / ads
        if p.has_attr("data-nosnippet"):
            continue

        parent_classes = " ".join(p.parent.get("class", []))
        p_classes = " ".join(p.get("class", []))
        bad_keywords = ["cookie", "notice", "ad", "advert", "promo"]

        if any(k in (parent_classes + p_classes).lower() for k in bad_keywords):
            continue

        paragraphs.append(text)

    paragraphs = clean_paragraphs(article)
    content = "\n\n".join(paragraphs)

    return {
        "title": title,
        "content": content
    }



if __name__ == "__main__":
    articles = search_commonhealth("卵巢")
    
    print(articles)

    for a in articles:
        data = extract_commonhealth_article(a["url"])
        print("=" * 50)
        print(data["title"])
        print(data["content"][:300], "...")