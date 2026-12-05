import os
import json
import re
import html
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont
import textwrap

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
CHANNEL_ID = os.environ["CHANNEL_ID"].strip()

FEEDS = [
    {
        "url": "https://www.bbc.com/uzbek/index.xml",
        "source": "BBC Ўзбек хизмати"
    },
    {
        "url": "https://kun.uz/news/rss",
        "source": "Kun.uz"
    },
    {
        "url": "https://www.gazeta.uz/uz/rss/",
        "source": "Gazeta.uz"
    },
]

STATE_FILE = "posted.json"
MAX_POSTS = 15


def clean_text(value):
    value = html.unescape(value or "")
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def get_tag(element, name):
    for child in element.iter():
        if child.tag.split("}")[-1].lower() == name.lower():
            return child.text or ""
    return ""


def get_news():
    for feed in FEEDS:
        feed_url = feed["url"]
        source = feed["source"]

        try:
            request = urllib.request.Request(
                feed_url,
                headers={"User-Agent": "GlobusNewsBot/1.0"}
            )

            with urllib.request.urlopen(request, timeout=20) as response:
                root = ET.fromstring(response.read())

            for item in root.iter():
                if item.tag.split("}")[-1].lower() not in ("item", "entry"):
                    continue

                title = clean_text(get_tag(item, "title"))
                description = clean_text(
                    get_tag(item, "description")
                    or get_tag(item, "summary")
                    or get_tag(item, "encoded")
                )

                link = get_tag(item, "link")

                if not link:
                    for child in item:
                        if child.tag.split("}")[-1].lower() == "link":
                            link = child.attrib.get("href", "")
                            break

                image_url = ""
                video_url = ""

                for child in item.iter():
                    tag = child.tag.split("}")[-1].lower()
                    media_url = (
                        child.attrib.get("url", "")
                        or child.attrib.get("href", "")
                    )
                    media_type = child.attrib.get("type", "").lower()

                    if not media_url.startswith("http"):
                        continue

                    if tag == "enclosure":
                        if "video" in media_type:
                            video_url = media_url
                        elif "image" in media_type:
                            image_url = media_url

                    elif tag in ("thumbnail", "content"):
                        if "video" in media_type:
                            video_url = media_url
                        elif "image" in media_type and not image_url:
                            image_url = media_url

                if title and link.startswith("http"):
                    yield {
                        "title": title,
                        "description": description,
                        "link": link,
                        "source": source,
                        "image": image_url,
                        "video": video_url
                    }

        except Exception as error:
            print("Манба хатоси:", feed_url, error)


def send_telegram(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHANNEL_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true"
    }).encode()

    request = urllib.request.Request(url, data=data)

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError("Telegram xatosi: " + str(result))


def send_news(news, message):
    if news.get("video"):
        method = "sendVideo"
        media_field = "video"
        media_url = news["video"]
    elif news.get("image"):
        method = "sendPhoto"
        media_field = "photo"
        media_url = news["image"]
    else:
        send_telegram(message)
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"

    data = {
        "chat_id": CHANNEL_ID,
        media_field: media_url,
        "caption": message[:1000],
        "parse_mode": "HTML"
    }

    try:
        request = urllib.request.Request(
            url,
            data=urllib.parse.urlencode(data).encode()
        )

        with urllib.request.urlopen(request, timeout=40) as response:
            result = json.loads(response.read())

        if not result.get("ok"):
            raise RuntimeError(str(result))

    except Exception as error:
        print("Media yuborilmadi, matn yuboriladi:", error)
        send_telegram(message)


def main():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            posted = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        posted = []

    sent = 0

    for news in get_news():
        if news["link"] in posted:
            continue

        safe_title = html.escape(news["title"])
        safe_description = html.escape(news["description"][:450])
        safe_link = html.escape(news["link"], quote=True)
        safe_source = html.escape(news["source"])

        message = (
            "🌍 <b>GLOBUS NEWS</b>\n\n"
            f"📰 <b>{safe_title}</b>\n\n"
            f"{safe_description}\n\n"
            f"📌 Манба: <b>{safe_source} хабар беришича</b>\n\n"
            f'🔗 <a href="{safe_link}">Батафсил</a>\n\n'
            "🌐 GLOBUS NEWS — Дунё хабарлари"
        )

        try:
            send_news(news, message)
        except Exception as error:
            print("Telegramga yuborishda xato:", error)
            continue

        posted.append(news["link"])
        posted = posted[-500:]
        sent += 1

        with open(STATE_FILE, "w", encoding="utf-8") as file:
            json.dump(posted, file, ensure_ascii=False, indent=2)

        print("Joylandi:", news["title"])

        if sent >= MAX_POSTS:
            break

    print(f"Jami joylangan yangiliklar: {sent}")


if __name__ == "__main__":
    main()

