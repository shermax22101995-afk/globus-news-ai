
import os
import re
import json
import html
import uuid
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, ImageEnhance

# ==============================
# GLOBUS NEWS SOZLAMALARI
# ==============================

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
CHANNEL_ID = os.environ["CHANNEL_ID"].strip()

MAX_POSTS = 3
POSTED_FILE = "posted.json"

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
    }
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; GlobusNewsBot/2.0)"
}

CATEGORY_WORDS = {
    "СИЁСАТ": [
        "президент", "ҳукумат", "парламент", "вазир",
        "сиёсат", "сайлов", "дипломат", "давлат раҳбари",
        "уруш", "музокара", "санкция", "president",
        "government", "election", "minister", "politics"
    ],
    "ИҚТИСОДИЁТ": [
        "иқтисод", "доллар", "сўм", "инфляция", "банк",
        "бизнес", "нарх", "савдо", "инвестиция", "бозор",
        "экспорт", "импорт", "economy", "market", "bank",
        "business", "price", "finance"
    ],
    "СПОРТ": [
        "футбол", "спорт", "чемпион", "ўйин", "мусобақа",
        "терма жамоа", "гол", "тренер", "олимпиада",
        "бокс", "теннис", "football", "sport", "match"
    ],
    "ТЕХНОЛОГИЯ": [
        "технология", "сунъий интеллект", "робот",
        "компьютер", "смартфон", "интернет", "илова",
        "кибер", "нейротармоқ", "technology",
        "artificial intelligence", "google", "apple"
    ]
}

ENGLISH_CATEGORIES = {
    "СИЁСАТ": "politics government parliament diplomacy",
    "ИҚТИСОДИЁТ": "economy business finance market",
    "СПОРТ": "sports football stadium",
    "ТЕХНОЛОГИЯ": "technology computer artificial intelligence",
    "ЖАҲОН": "world international news"
}


# ==============================
# INTERNET
# ==============================

def download(url, timeout=25):
    request = urllib.request.Request(url, headers=HEADERS)

    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


# ==============================
# MATNNI TOZALASH
# ==============================

def clean_text(value):
    if not value:
        return ""

    value = html.unescape(str(value))
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def find_child(element, names):
    for child in element.iter():
        tag = child.tag.lower()

        for name in names:
            if tag.endswith(name.lower()):
                return child

    return None


def get_element_text(element, names):
    child = find_child(element, names)

    if child is None:
        return ""

    return clean_text("".join(child.itertext()))


def get_link(item):
    for child in item:
        if child.tag.lower().endswith("link"):
            href = child.attrib.get("href", "").strip()
            text = (child.text or "").strip()

            if href:
                return href

            if text:
                return text

    guid = find_child(item, ["guid", "id"])

    if guid is not None:
        return (guid.text or "").strip()

    return ""


# ==============================
# RSS RASMLARINI TOPISH
# ==============================

def get_rss_image(item):
    for element in item.iter():
        tag = element.tag.lower()

        if tag.endswith("enclosure") or tag.endswith("content"):
            image_url = element.attrib.get("url", "")

            media_type = element.attrib.get("type", "").lower()

            if image_url and (
                "image" in media_type
                or image_url.lower().endswith(
                    (".jpg", ".jpeg", ".png", ".webp")
                )
            ):
                return image_url

        if tag.endswith("thumbnail"):
            image_url = (
                element.attrib.get("url")
                or element.attrib.get("href")
            )

            if image_url:
                return image_url

    # HTML ichidagi img tegini izlash
    for element in item.iter():
        tag = element.tag.lower()

        if tag.endswith("encoded") or tag.endswith("description"):
            content = "".join(element.itertext())

            match = re.search(
                r'<img[^>]+src=["\']([^"\']+)["\']',
                content,
                re.IGNORECASE
            )

            if match:
                return html.unescape(match.group(1))

    return None


# ==============================
# YANGILIKLARNI OLISH
# ==============================

def get_news():
    news_list = []

    for feed in FEEDS:
        try:
            print("RSS tekshirilmoqda:", feed["source"])

            raw = download(feed["url"])
            root = ET.fromstring(raw)

            items = [
                item for item in root.iter()
                if item.tag.lower().endswith("item")
                or item.tag.lower().endswith("entry")
            ]

            print(
                feed["source"],
                "yangiliklar soni:",
                len(items)
            )

            for item in items:
                title = get_element_text(item, ["title"])
                description = get_element_text(
                    item,
                    ["description", "summary", "encoded"]
                )

                link = get_link(item)
                image_url = get_rss_image(item)

                if not title or not link:
                    continue

                news_list.append({
                    "title": title,
                    "description": description,
                    "link": link,
                    "source": feed["source"],
                    "image_url": image_url
                })

        except Exception as error:
            print(
                "RSS XATOSI:",
                feed["source"],
                str(error)
            )

    # Bir xil havolalarni olib tashlash
    unique = []
    seen = set()

    for news in news_list:
        if news["link"] not in seen:
            unique.append(news)
            seen.add(news["link"])

    return unique


# ==============================
# MAVZUNI ANIQLASH
# ==============================

def get_category(title, description=""):
    text = (title + " " + description).lower()

    for category, words in CATEGORY_WORDS.items():
        if any(word in text for word in words):
            return category

    return "ЖАҲОН"


# ==============================
# RSS DAN RASM YUKLASH
# ==============================

def get_rss_photo(image_url):
    if not image_url:
        return None

    try:
        data = download(image_url, timeout=30)

        image = Image.open(BytesIO(data))
        image.verify()

        print("RSS rasmi topildi:", image_url)

        return data

    except Exception as error:
        print("RSS rasmi yuklanmadi:", str(error))
        return None


# ==============================
# WIKIMEDIA COMMONS
# ==============================

def search_commons_image(title, category):
    queries = []

    # Avval sarlavha bo'yicha qidirish
    words = re.findall(
        r"[a-zA-Zа-яА-ЯёЁўқғҳЎҚҒҲ0-9]+",
        title
    )

    stop_words = {
        "ва", "бу", "учун", "билан", "ҳам",
        "бир", "the", "and", "for", "with",
        "from", "that", "ҳақида", "бўйича"
    }

    useful_words = [
        word for word in words
        if word.lower() not in stop_words and len(word) > 2
    ]

    if useful_words:
        queries.append(" ".join(useful_words[:4]))

    # Keyin mavzu bo'yicha qidirish
    queries.append(
        ENGLISH_CATEGORIES.get(category, "world news")
    )

    for query in queries:
        try:
            params = {
                "action": "query",
                "generator": "search",
                "gsrsearch": "filetype:bitmap " + query,
                "gsrnamespace": "6",
                "gsrlimit": "8",
                "prop": "imageinfo",
                "iiprop": "url",
                "iiurlwidth": "1200",
                "format": "json"
            }

            url = (
                "https://commons.wikimedia.org/w/api.php?"
                + urllib.parse.urlencode(params)
            )

            data = json.loads(download(url).decode("utf-8"))
            pages = data.get("query", {}).get("pages", {})

            for page in pages.values():
                info = page.get("imageinfo", [])

                if not info:
                    continue

                image_url = info[0].get("thumburl")

                if not image_url:
                    continue

                image_data = download(
                    image_url,
                    timeout=35
                )

                test = Image.open(BytesIO(image_data))
                test.verify()

                file_title = page.get(
                    "title", ""
                ).replace(" ", "_")

                commons_link = (
                    "https://commons.wikimedia.org/wiki/"
                    + urllib.parse.quote(file_title)
                )

                print("Commons rasmi topildi:", file_title)

                return image_data, commons_link

        except Exception as error:
            print(
                "Commons qidiruv xatosi:",
                query,
                str(error)
            )

    return None, None


# ==============================
# SHRIFT
# ==============================

def load_font(size, bold=False):
    paths = [
        (
            "/usr/share/fonts/truetype/dejavu/"
            + ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
        ),
        (
            "/usr/share/fonts/truetype/liberation2/"
            + (
                "LiberationSans-Bold.ttf"
                if bold
                else "LiberationSans-Regular.ttf"
            )
        )
    ]

    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass

    return ImageFont.load_default()


# ==============================
# RASM DIZAYNI
# ==============================

def create_branded_image(image_data, title, category):
    if image_data:
        image = Image.open(
            BytesIO(image_data)
        ).convert("RGB")
    else:
        image = Image.new(
            "RGB",
            (1200, 675),
            "#17283D"
        )

    image = ImageEnhance.Color(image).enhance(0.9)
    image = ImageEnhance.Contrast(image).enhance(1.08)

    width, height = image.size

    if width == 0 or height == 0:
        raise ValueError("Rasm o'lchami noto'g'ri")

    ratio = max(1200 / width, 675 / height)

    image = image.resize((
        int(width * ratio),
        int(height * ratio)
    ))

    left = (image.width - 1200) // 2
    top = (image.height - 675) // 2

    image = image.crop((
        left,
        top,
        left + 1200,
        top + 675
    ))

    overlay = Image.new(
        "RGBA",
        (1200, 675),
        (0, 0, 0, 0)
    )

    overlay_draw = ImageDraw.Draw(overlay)

    for y in range(300, 675):
        alpha = int(225 * (y - 300) / 375)

        overlay_draw.line(
            (0, y, 1200, y),
            fill=(5, 12, 22, alpha)
        )

    overlay_draw.rounded_rectangle(
        (40, 35, 390, 105),
        radius=18,
        fill=(8, 18, 30, 225)
    )

    image = Image.alpha_composite(
        image.convert("RGBA"),
        overlay
    )

    draw = ImageDraw.Draw(image)

    draw.text(
        (65, 48),
        "GLOBUS NEWS",
        font=load_font(36, True),
        fill="#FFFFFF"
    )

    draw.rounded_rectangle(
        (55, 430, 330, 480),
        radius=12,
        fill="#D6B66D"
    )

    draw.text(
        (75, 440),
        category,
        font=load_font(22, True),
        fill="#152238"
    )

    font = load_font(38, True)
    words = title.split()

    lines = []
    current = ""

    for word in words:
        test = (current + " " + word).strip()

        if draw.textbbox((0, 0), test, font=font)[2] > 1080:
            if current:
                lines.append(current)

            current = word
        else:
            current = test

    if current:
        lines.append(current)

    y = 500

    for line in lines[:2]:
        draw.text(
            (58, y),
            line,
            font=font,
            fill="#FFFFFF",
            stroke_width=1,
            stroke_fill="#111111"
        )

        y += 50

    if not image_data:
        draw.text(
            (850, 48),
            "RASМ TOPILMADI",
            font=load_font(20, True),
            fill="#FFD36B"
        )

    draw.text(
        (58, 635),
        "DUNYO XABARLARI",
        font=load_font(19, True),
        fill="#E7E7E7"
    )

    output = BytesIO()

    image.convert("RGB").save(
        output,
        format="JPEG",
        quality=88
    )

    output.seek(0)

    return output


# ==============================
# TELEGRAMGA RASM YUBORISH
# ==============================

def send_photo(photo, caption):
    url = (
        f"https://api.telegram.org/bot"
        f"{BOT_TOKEN}/sendPhoto"
    )

    boundary = "----GlobusBoundary" + uuid.uuid4().hex
    body = BytesIO()

    def add_field(name, value):
        body.write(f"--{boundary}\r\n".encode())

        body.write(
            (
                f'Content-Disposition: form-data; '
                f'name="{name}"\r\n\r\n'
            ).encode()
        )

        body.write(str(value).encode("utf-8"))
        body.write(b"\r\n")

    add_field("chat_id", CHANNEL_ID)
    add_field("caption", caption)
    add_field("parse_mode", "HTML")

    body.write(f"--{boundary}\r\n".encode())

    body.write(
        b'Content-Disposition: form-data; '
        b'name="photo"; filename="globus.jpg"\r\n'
    )

    body.write(b"Content-Type: image/jpeg\r\n\r\n")
    body.write(photo.getvalue())
    body.write(b"\r\n")
    body.write(f"--{boundary}--\r\n".encode())

    request = urllib.request.Request(
        url,
        data=body.getvalue(),
        headers={
            "Content-Type":
            f"multipart/form-data; boundary={boundary}"
        }
    )

    response = download_request(request, 60)

    result = json.loads(response.decode("utf-8"))

    if not result.get("ok"):
        raise Exception(
            "Telegram sendPhoto xatosi: " + str(result)
        )


def download_request(request, timeout=30):
    with urllib.request.urlopen(
        request,
        timeout=timeout
    ) as response:
        return response.read()


# ==============================
# TELEGRAM MATN YUBORISH
# ==============================

def send_message(message):
    url = (
        f"https://api.telegram.org/bot"
        f"{BOT_TOKEN}/sendMessage"
    )

    data = urllib.parse.urlencode({
        "chat_id": CHANNEL_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true"
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers=HEADERS
    )

    result = json.loads(
        download_request(request, 30).decode("utf-8")
    )

    if not result.get("ok"):
        raise Exception(
            "Telegram sendMessage xatosi: " + str(result)
        )


# ==============================
# YUBORILGAN XABARLAR TARIXI
# ==============================

def load_posted():
    try:
        with open(
            POSTED_FILE,
            "r",
            encoding="utf-8"
        ) as file:
            data = json.load(file)

            if isinstance(data, list):
                return data

            return []

    except FileNotFoundError:
        return []

    except Exception as error:
        print("posted.json o'qish xatosi:", error)
        return []


def save_posted(posted):
    # Oxirgi 3000 ta havolani saqlash
    posted = posted[-3000:]

    with open(
        POSTED_FILE,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            posted,
            file,
            ensure_ascii=False,
            indent=2
        )


# ==============================
# ASOSIY AGENT
# ==============================

def main():
    print("================================")
    print("GLOBUS NEWS AGENT ISHGA TUSHDI")
    print("================================")

    posted = load_posted()
    posted_set = set(posted)

    news_list = get_news()

    print("Jami topilgan yangiliklar:", len(news_list))

    if not news_list:
        print("RSS manbalaridan yangilik olinmadi.")
        return

    count = 0

    for news in news_list:
        if count >= MAX_POSTS:
            break

        link = news["link"]

        if link in posted_set:
            continue

        print("--------------------------------")
        print("Yangilik:", news["title"])

        category = get_category(
            news["title"],
            news["description"]
        )

        image_data = get_rss_photo(
            news.get("image_url")
        )

        commons_link = None

        if not image_data:
            image_data, commons_link = search_commons_image(
                news["title"],
                category
            )

        branded_image = create_branded_image(
            image_data,
            news["title"],
            category
        )

        title = html.escape(news["title"])
        description = html.escape(
            news["description"][:350]
        )

        source = html.escape(news["source"])
        safe_link = html.escape(link, quote=True)

        caption = (
            f"🌍 <b>GLOBUS NEWS</b>\n\n"
            f"📰 <b>{title}</b>\n\n"
            f"{description}\n\n"
            f"📌 Манба: {source}\n"
            f"🔗 <a href=\"{safe_link}\">Батафсил</a>\n"
        )

        if commons_link:
            safe_commons = html.escape(
                commons_link,
                quote=True
            )

            caption += (
                f"📷 <a href=\"{safe_commons}\">"
                f"Сурат манбаси</a>\n"
            )

        caption += (
            "\n🌐 <b>GLOBUS NEWS — Дунё хабарлари</b>"
        )

        # Telegram rasmli xabar caption limiti
        caption = caption[:1000]

        try:
            send_photo(branded_image, caption)

            posted.append(link)
            posted_set.add(link)
            save_posted(posted)

            count += 1

            print(
                "MUVAFFAQIYAT: rasmli xabar yuborildi:",
                news["title"]
            )

        except Exception as error:
            print(
                "RASM YUBORISH XATOSI:",
                str(error)
            )

            # Rasm yuborilmasa, matnli xabar yuborib ko'rish
            try:
                send_message(caption)

                posted.append(link)
                posted_set.add(link)
                save_posted(posted)

                count += 1

                print(
                    "MUVAFFAQIYAT: matnli xabar yuborildi:",
                    news["title"]
                )

            except Exception as text_error:
                print(
                    "TELEGRAM YUBORISH XATOSI:",
                    str(text_error)
                )

    print("================================")
    print("JAMI JOYLANGAN XABARLAR:", count)
    print("GLOBUS NEWS AGENT TUGADI")
    print("================================")


if __name__ == "__main__":
    main()
