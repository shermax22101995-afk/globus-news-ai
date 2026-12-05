
import os
import re
import json
import html
import time
import random
import logging
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

from io import BytesIO
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter


# =========================================================
# GLOBUS NEWS — BEPUL AVTOMATIK YANGILIK AGENTI
# =========================================================

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
CHANNEL_ID = os.environ["CHANNEL_ID"].strip()

POSTED_FILE = "posted.json"
MAX_POSTS_PER_RUN = 2
MAX_NEWS_AGE_HOURS = 48

BOT_NAME = "GLOBUS NEWS"
USER_AGENT = "GlobusNewsBot/1.0 (news aggregator)"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


FEEDS = [
    {
        "url": "https://www.bbc.com/uzbek/index.xml",
        "source": "BBC ЎЗБЕК ХИЗМАТИ"
    },
    {
        "url": "https://kun.uz/news/rss",
        "source": "KUN.UZ"
    },
    {
        "url": "https://www.gazeta.uz/oz/rss/",
        "source": "GAZETA.UZ"
    }
]


# =========================================================
# LOTINCHADAN ЎЗБЕК КИРИЛЛИГА ЎТКАЗИШ
# =========================================================

def to_cyrillic(text):
    if not text:
        return ""

    text = str(text)

    if re.search(r"[А-Яа-яЎўҚқҒғҲҳЁё]", text):
        return text

    replacements = [
        ("O‘", "Ў"), ("O'", "Ў"), ("Oʻ", "Ў"),
        ("o‘", "ў"), ("o'", "ў"), ("oʻ", "ў"),
        ("G‘", "Ғ"), ("G'", "Ғ"), ("Gʻ", "Ғ"),
        ("g‘", "ғ"), ("g'", "ғ"), ("gʻ", "ғ"),
        ("Sh", "Ш"), ("SH", "Ш"), ("sh", "ш"),
        ("Ch", "Ч"), ("CH", "Ч"), ("ch", "ч"),
        ("Yo", "Ё"), ("YO", "Ё"), ("yo", "ё"),
        ("Yu", "Ю"), ("YU", "Ю"), ("yu", "ю"),
        ("Ya", "Я"), ("YA", "Я"), ("ya", "я"),
        ("Ye", "Е"), ("YE", "Е"), ("ye", "е"),
        ("Ng", "НГ"), ("NG", "НГ"), ("ng", "нг")
    ]

    for old, new in replacements:
        text = text.replace(old, new)

    table = str.maketrans({
        "A": "А", "a": "а",
        "B": "Б", "b": "б",
        "D": "Д", "d": "д",
        "E": "Е", "e": "е",
        "F": "Ф", "f": "ф",
        "G": "Г", "g": "г",
        "H": "Ҳ", "h": "ҳ",
        "I": "И", "i": "и",
        "J": "Ж", "j": "ж",
        "K": "К", "k": "к",
        "L": "Л", "l": "л",
        "M": "М", "m": "м",
        "N": "Н", "n": "н",
        "O": "О", "o": "о",
        "P": "П", "p": "п",
        "Q": "Қ", "q": "қ",
        "R": "Р", "r": "р",
        "S": "С", "s": "с",
        "T": "Т", "t": "т",
        "U": "У", "u": "у",
        "V": "В", "v": "в",
        "X": "Х", "x": "х",
        "Y": "Й", "y": "й",
        "Z": "З", "z": "з",
        "W": "В", "w": "в"
    })

    return text.translate(table)


# =========================================================
# MATN TOZALASH
# =========================================================

def clean_text(value):
    if not value:
        return ""

    value = html.unescape(str(value))
    value = re.sub(r"<script.*?</script>", " ", value, flags=re.I | re.S)
    value = re.sub(r"<style.*?</style>", " ", value, flags=re.I | re.S)
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"https?://\S+", "", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def request_url(url, timeout=20):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "*/*"
        }
    )

    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


# =========================================================
# RSS YANGILIKLARINI O'QISH
# =========================================================

def local_tag(tag):
    return tag.split("}")[-1].lower()


def find_value(element, names):
    for child in element.iter():
        tag = local_tag(child.tag)

        if tag in names:
            value = child.text or ""

            if value.strip():
                return value.strip()

            for key, val in child.attrib.items():
                if key.lower() in ("url", "href"):
                    return val

    return ""


def get_item_link(item):
    for child in item:
        if local_tag(child.tag) == "link":
            href = child.attrib.get("href")

            if href:
                return href.strip()

            if child.text:
                return child.text.strip()

    return find_value(item, ["guid"])


def get_item_image(item):
    for child in item.iter():
        tag = local_tag(child.tag)

        if tag in ("enclosure", "content", "thumbnail"):
            image_url = (
                child.attrib.get("url")
                or child.attrib.get("href")
            )

            if image_url and re.search(
                r"\.(jpg|jpeg|png|webp)(\?|$)",
                image_url,
                re.I
            ):
                return image_url

    description = find_value(
        item,
        ["description", "summary", "encoded"]
    )

    match = re.search(
        r'<img[^>]+src=["\']([^"\']+)["\']',
        description,
        re.I
    )

    if match:
        return html.unescape(match.group(1))

    return ""


def parse_date(date_text):
    if not date_text:
        return None

    try:
        from email.utils import parsedate_to_datetime

        date_value = parsedate_to_datetime(date_text)

        if date_value.tzinfo is None:
            date_value = date_value.replace(tzinfo=timezone.utc)

        return date_value.astimezone(timezone.utc)

    except Exception:
        return None


def get_news():
    all_news = []
    seen_links = set()

    for feed in FEEDS:
        try:
            logging.info("RSS tekshirilmoqda: %s", feed["source"])

            raw = request_url(feed["url"])
            root = ET.fromstring(raw)

            items = [
                element for element in root.iter()
                if local_tag(element.tag) in ("item", "entry")
            ]

            for item in items:
                title = clean_text(
                    find_value(item, ["title"])
                )

                description = clean_text(
                    find_value(item, ["description", "summary", "encoded"])
                )

                link = get_item_link(item)
                image_url = get_item_image(item)

                if not title or not link:
                    continue

                if link in seen_links:
                    continue

                seen_links.add(link)

                date_text = find_value(
                    item,
                    ["pubdate", "published", "updated", "date"]
                )

                published = parse_date(date_text)

                if published:
                    age = datetime.now(timezone.utc) - published

                    if age > timedelta(hours=MAX_NEWS_AGE_HOURS):
                        continue

                if len(description) < 40:
                    description = title

                all_news.append({
                    "title": title,
                    "description": description,
                    "link": link,
                    "image": image_url,
                    "source": feed["source"],
                    "published": published.isoformat() if published else ""
                })

        except Exception as error:
            logging.warning(
                "RSS xatosi (%s): %s",
                feed["source"],
                error
            )

    logging.info("Jami topilgan yangiliklar: %s", len(all_news))

    return all_news


# =========================================================
# TAKRORIY YANGILIKLARNI NAZORAT QILISH
# =========================================================

def load_posted():
    if not os.path.exists(POSTED_FILE):
        return []

    try:
        with open(POSTED_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        return data if isinstance(data, list) else []

    except Exception:
        return []


def save_posted(posted):
    posted = posted[-3000:]

    with open(POSTED_FILE, "w", encoding="utf-8") as file:
        json.dump(posted, file, ensure_ascii=False, indent=2)


# =========================================================
# RASM YUKLASH
# =========================================================

def download_image(url):
    if not url:
        return None

    try:
        raw = request_url(url, timeout=20)

        if len(raw) > 12 * 1024 * 1024:
            return None

        image = Image.open(BytesIO(raw))
        image.load()
        image = image.convert("RGB")

        if image.width < 250 or image.height < 150:
            return None

        return image

    except Exception as error:
        logging.warning("RSS rasmi yuklanmadi: %s", error)
        return None


def commons_image(title):
    try:
        search_text = urllib.parse.quote(title[:100])

        api_url = (
            "https://commons.wikimedia.org/w/api.php"
            "?action=query"
            "&generator=search"
            "&gsrnamespace=6"
            "&gsrlimit=8"
            "&prop=imageinfo"
            "&iiprop=url"
            "&iiurlwidth=1400"
            "&format=json"
            "&gsrsearch=" + search_text
        )

        data = json.loads(request_url(api_url).decode("utf-8"))

        pages = data.get("query", {}).get("pages", {})

        candidates = []

        for page in pages.values():
            image_info = page.get("imageinfo", [])

            if not image_info:
                continue

            image_url = (
                image_info[0].get("thumburl")
                or image_info[0].get("url")
            )

            if image_url:
                candidates.append(image_url)

        random.shuffle(candidates)

        for image_url in candidates[:5]:
            image = download_image(image_url)

            if image:
                return image

    except Exception as error:
        logging.warning("Commons qidiruv xatosi: %s", error)

    return None


# =========================================================
# BEPUL PROFESSIONAL RASM KARTASI YASASH
# =========================================================

def get_font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",

        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]

    for path in paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass

    return ImageFont.load_default()


def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines = []
    current = ""

    for word in words:
        test = (current + " " + word).strip()

        if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word

    if current:
        lines.append(current)

    return lines


def make_news_image(news):
    width, height = 1280, 720

    background = download_image(news.get("image", ""))

    if background is None:
        background = commons_image(news["title"])

    if background is None:
        background = Image.new(
            "RGB",
            (width, height),
            (20, 30, 48)
        )

    background = background.resize(
        (width, height),
        Image.Resampling.LANCZOS
    )

    background = ImageEnhance.Color(background).enhance(0.8)
    background = ImageEnhance.Contrast(background).enhance(1.1)
    background = background.filter(ImageFilter.GaussianBlur(0.5))

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw_overlay = ImageDraw.Draw(overlay)

    for y in range(height):
        alpha = int(40 + (y / height) * 190)
        draw_overlay.line(
            (0, y, width, y),
            fill=(5, 12, 25, alpha)
        )

    background = Image.alpha_composite(
        background.convert("RGBA"),
        overlay
    )

    draw = ImageDraw.Draw(background)

    # Yuqori brend paneli
    draw.rounded_rectangle(
        (55, 45, 410, 112),
        radius=18,
        fill=(190, 25, 35, 245)
    )

    brand_font = get_font(34, True)
    draw.text(
        (78, 58),
        "GLOBUS NEWS",
        font=brand_font,
        fill=(255, 255, 255)
    )

    # Yangilik sarlavhasi
    title = to_cyrillic(news["title"])
    title = title[:180]

    title_font = get_font(51, True)
    lines = wrap_text(draw, title, title_font, 1120)[:4]

    y = 390

    for line in lines:
        draw.text(
            (65, y),
            line,
            font=title_font,
            fill=(255, 255, 255),
            stroke_width=2,
            stroke_fill=(0, 0, 0)
        )

        y += 66

    # Pastki panel
    draw.rectangle(
        (0, 665, width, height),
        fill=(180, 20, 35, 235)
    )

    footer_font = get_font(25, True)

    draw.text(
        (65, 680),
        "ЭНГ СЎНГГИ ХАБАРЛАР",
        font=footer_font,
        fill=(255, 255, 255)
    )

    output = BytesIO()
    background.convert("RGB").save(
        output,
        format="JPEG",
        quality=88,
        optimize=True
    )

    output.seek(0)
    output.name = "globus_news.jpg"

    return output


# =========================================================
# TELEGRAM API
# =========================================================

def telegram_request(method, fields=None, photo=None):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"

    if photo is None:
        body = urllib.parse.urlencode(fields or {}).encode("utf-8")

        request = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/x-www-form-urlencoded"
            }
        )

    else:
        boundary = "----GlobusNewsBoundary" + str(int(time.time() * 1000))
        body = bytearray()

        for key, value in (fields or {}).items():
            body.extend(f"--{boundary}\r\n".encode())
            body.extend(
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode()
            )
            body.extend(str(value).encode("utf-8"))
            body.extend(b"\r\n")

        body.extend(f"--{boundary}\r\n".encode())
        body.extend(
            b'Content-Disposition: form-data; name="photo"; filename="news.jpg"\r\n'
        )
        body.extend(b"Content-Type: image/jpeg\r\n\r\n")
        body.extend(photo.getvalue())
        body.extend(b"\r\n")
        body.extend(f"--{boundary}--\r\n".encode())

        request = urllib.request.Request(
            url,
            data=bytes(body),
            headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}"
            }
        )

    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            result = json.loads(response.read().decode("utf-8"))

        if not result.get("ok"):
            raise RuntimeError(result)

        return result

    except Exception as error:
        logging.error("Telegram API xatosi: %s", error)
        raise


# =========================================================
# YANGILIK MATNINI TAYYORLASH
# =========================================================

def create_caption(news):
    title = to_cyrillic(news["title"][:120])
    description = to_cyrillic(news["description"][:280])
    source = news["source"]

    caption = (
        f"📰 {title}\n\n"
        f"{description}\n\n"
        f"📌 Манба: {source}\n"
        f"🌐 Батафсил: {news['link']}\n\n"
        f"🔔 @globus_xabarlar"
    )

    # Telegram rasm ostidagi matn chegarasi
    if len(caption) > 1000:
        description = description[:150]
        caption = (
            f"📰 {title}\n\n"
            f"{description}\n\n"
            f"📌 Манба: {source}\n"
            f"🌐 {news['link']}\n\n"
            f"🔔 @globus_xabarlar"
        )

    return caption


def publish_news(news):
    caption = create_caption(news)

    try:
        image = make_news_image(news)

        telegram_request(
            "sendPhoto",
            fields={
                "chat_id": CHANNEL_ID,
                "caption": caption
            },
            photo=image
        )

        logging.info("MUVAFFAQIYAT: rasm va yangilik joylandi")

    except Exception as photo_error:
        logging.warning(
            "Rasm bilan yuborilmadi, matn yuborish sinab ko'riladi: %s",
            photo_error
        )

        telegram_request(
            "sendMessage",
            fields={
                "chat_id": CHANNEL_ID,
                "text": caption,
                "disable_web_page_preview": "false"
            }
        )

        logging.info("MUVAFFAQIYAT: matnli yangilik joylandi")


# =========================================================
# ASOSIY AGENT
# =========================================================

def main():
    logging.info("======================================")
    logging.info("GLOBUS NEWS AGENT ISHGA TUSHDI")
    logging.info("======================================")

    posted = load_posted()
    posted_set = set(posted)

    news_list = get_news()

    if not news_list:
        logging.info("Hozircha yangi yangilik topilmadi")
        save_posted(posted)
        return

    new_news = [
        news for news in news_list
        if news["link"] not in posted_set
    ]

    logging.info("Yangi yangiliklar: %s", len(new_news))

    published_count = 0

    for news in new_news:
        if published_count >= MAX_POSTS_PER_RUN:
            break

        try:
            logging.info("Tayyorlanmoqda: %s", news["title"])

            publish_news(news)

            posted.append(news["link"])
            posted_set.add(news["link"])

            save_posted(posted)

            published_count += 1
            time.sleep(3)

        except Exception as error:
            logging.error(
                "YANGILIK JOYLASHDA XATO: %s",
                error
            )

    save_posted(posted)

    logging.info("======================================")
    logging.info("JAMI JOYLANGAN XABARLAR: %s", published_count)
    logging.info("GLOBUS NEWS AGENT ISHINI YAKUNLADI")
    logging.info("======================================")


if __name__ == "__main__":
    main()
