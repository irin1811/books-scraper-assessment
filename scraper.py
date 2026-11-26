"""Scrape all books from books.toscrape.com into books.csv.

Run: python scraper.py
Needs: requests, beautifulsoup4
"""
import csv
import logging
import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
DELAY_SECONDS = 0.2          # polite pause between requests
TIMEOUT = 15                 # never hang forever
RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
FIELDS = ["title", "category", "price_gbp", "rating",
          "stock_count", "upc", "num_reviews", "product_url"]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler("scraper.log"), logging.StreamHandler()],
)


def make_session():
    """Session with a User-Agent and automatic retries with backoff."""
    session = requests.Session()
    session.headers["User-Agent"] = "assessment-scraper/1.0 (candidate; contact: irinrosesiju@gmail.com)"
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def get_soup(session, url):
    resp = session.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    resp.encoding = "utf-8"  # site omits charset; avoids "Â£" garbage
    time.sleep(DELAY_SECONDS)
    return BeautifulSoup(resp.text, "html.parser")


def get_book_urls(session):
    """Walk every listing page via the 'next' link and collect book URLs."""
    urls, page_url = [], START_URL
    while page_url:
        try:
            soup = get_soup(session, page_url)
        except Exception as exc:  # keep what we have instead of crashing
            logging.error("FAILED listing page %s: %s", page_url, exc)
            break
        for a in soup.select("article.product_pod h3 a"):
            urls.append(urljoin(page_url, a["href"]))  # relative -> absolute
        nxt = soup.select_one("li.next a")
        page_url = urljoin(page_url, nxt["href"]) if nxt else None
        logging.info("Collected %d book URLs so far", len(urls))
    return list(dict.fromkeys(urls))  # remove duplicates, keep order


def parse_book(soup, url):
    """Extract one row from a detail page."""
    # Product information table as {label: value}
    info = {tr.th.text.strip(): tr.td.text.strip() for tr in soup.select("table.table-striped tr")}

    # Breadcrumb: Home > Books > <Category> > <Title>
    category = soup.select("ul.breadcrumb li")[2].text.strip()

    rating_class = soup.select_one("p.star-rating")["class"]  # ['star-rating', 'Three']
    rating = RATING_MAP.get(rating_class[1])
    if rating is None:
        raise ValueError(f"Unknown rating class: {rating_class}")

    price = re.search(r"[\d.]+", info["Price (incl. tax)"])
    stock = re.search(r"(\d+) available", info["Availability"])

    return {
        "title": soup.select_one("div.product_main h1").text.strip(),
        "category": category,
        "price_gbp": float(price.group()) if price else None,
        "rating": rating,
        "stock_count": int(stock.group(1)) if stock else None,
        "upc": info.get("UPC"),
        "num_reviews": int(info["Number of reviews"]),
        "product_url": url,
    }


def main():
    start = time.time()
    session = make_session()
    urls = get_book_urls(session)
    if len(urls) != 1000:
        logging.warning("Expected 1000 book URLs but found %d", len(urls))

    rows, failed = [], []
    try:
        for i, url in enumerate(urls, 1):
            try:
                rows.append(parse_book(get_soup(session, url), url))
            except Exception as exc:  # one bad page must not kill the run
                logging.error("FAILED %s: %s", url, exc)
                failed.append(url)
            if i % 100 == 0:
                logging.info("Scraped %d/%d", i, len(urls))
    except KeyboardInterrupt:  # Ctrl+C: still save what we have
        logging.warning("Interrupted, saving %d rows collected so far", len(rows))

    with open("books.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    logging.info("Done: %d rows, %d failed, %.0f seconds", len(rows), len(failed), time.time() - start)
    if failed:
        with open("failed_urls.txt", "w") as f:
            f.write("\n".join(failed))


if __name__ == "__main__":
    main()