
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

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
CHANNEL_ID = os.environ["CHANNEL_ID"].strip()

MAX_POSTS = 15
POSTED_FILE = "posted.json"

FEEDS = [
    {"url": "https://www.bbc.com/uzbek/index.xml", "source": "BBC Ўзбек хизмати"},
    {"url": "https://kun.uz/news/rss", "source": "Kun.uz"},
    {"url": "https://www.gazeta.uz/uz/rss/", "source": "Gazeta.uz"}
]

HEADERS = {
    "User-Agent": "GlobusNewsBot/1.0 (news image search)"
}

CATEGORY_WORDS = {
    "СИЁСАТ": [
        "президент", "ҳукумат", "парламент", "вазир",
        "сиёсат", "сайлов", "дипломат", "давлат раҳбари",
        "уруш", "музокара", "санкция", "president",
        "government", "election", "minister"
    ],
    "ИҚТИСОДИЁТ": [
        "иқтисод", "доллар", "сўм", "инфляция", "банк",
        "бизнес", "нарх", "савдо", "инвестиция", "бозор",
        "экспорт", "импорт", "economy", "market", "bank",
        "business", "price"
    ],
    "СПОРТ": [
        "футбол", "спорт", "чемпион", "ўйин", "мусобақа",
        "терма жамоа", "гол", "тренер", "олимпиада",
        "бокс", "теннис", "football", "sport", "match"
    ],
    "ТЕХНОЛОГИЯ": [
        "технология", "сунъий интеллект", "робот",
        "компьютер", "смартфон", "интернет", "илова",
        "кибер", "нейротармоқ", "technology", "artificial intelligence",
        "google", "apple"
    ]
}

ENGLISH_CATEGORIES = {
    "СИЁСАТ": "politics government parliament diplomacy",
    "ИҚТИСОДИЁТ": "economy business finance market",
    "СПОРТ": "sports football stadium",
    "ТЕХНОЛОГИЯ": "technology computer artificial intelligence",
    "ЖАҲОН": "world news international"
}


def request_url(url, timeout=25):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def clean_text(value):
    if not value:
        return ""
    value = html.unescape(value)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def get_tag(element, name):
    for child in element.iter():
        if child.tag.lower().endswith(name.lower()):
            return child
    return None


def get_category(title):
    text = title.lower()

    for category, words in CATEGORY_WORDS.items():
        if any(word in text for word in words):
            return category

    return "ЖАҲОН"


def get_news():
    news_list = []

    for feed in FEEDS:
        try:
            root = ET.fromstring(request_url(feed["url"]))

            items = [
                item for item in root.iter()
                if item.tag.lower().endswith("item")
                or item.tag.lower().endswith("entry")
            ]

            for item in items:
                title_tag = get_tag(item, "title")
                link_tag = get_tag(item, "link")
                desc_tag = get_tag(item, "description")

                title = clean_text(
                    title_tag.text if title_tag is not None else ""
                )

                link = ""
                if link_tag is not None:
                    link = (
                        link_tag.attrib.get("href")
                        or link_tag.text
                        or ""
                    ).strip()

                description = clean_text(
                    desc_tag.text if desc_tag is not None else ""
                )

                if title and link:
                    news_list.append({
                        "title": title,
                        "description": description,
                        "link": link,
                        "source": feed["source"]
                    })

        except Exception as error:
            print("RSS xatosi:", feed["source"], error)

    return news_list


def search_commons_image(title, category):
    """
    Wikimedia Commons bazasidan yangilik mavzusiga
    mos surat qidiradi. API token talab qilmaydi.
    """

    try:
        # Sarlavhadagi keraksiz so'zlarni olib tashlash
        words = re.findall(r"[a-zA-Zа-яА-ЯёЁўқғҳЎҚҒҲ0-9]+", title)

        stop_words = {
            "ва", "бу", "учун", "билан", "ҳам", "бир",
            "the", "and", "for", "with", "from", "that",
            "ҳақида", "бўйича", "янги", "энди"
        }

        useful_words = [
            word for word in words
            if word.lower() not in stop_words and len(word) > 2
        ]

        # Qidiruv so'rovi
        title_query = " ".join(useful_words[:5])
        category_query = ENGLISH_CATEGORIES.get(category, "world news")

        queries = []

        if title_query:
            queries.append(title_query)

        queries.append(category_query)

        for query in queries:
            params = {
                "action": "query",
                "generator": "search",
                "gsrsearch": "filetype:bitmap " + query,
                "gsrnamespace": "6",
                "gsrlimit": "10",
                "prop": "imageinfo",
                "iiprop": "url",
                "iiurlwidth": "1200",
                "format": "json"
            }

            url = (
                "https://commons.wikimedia.org/w/api.php?"
                + urllib.parse.urlencode(params)
            )

            data = json.loads(request_url(url).decode("utf-8"))
            pages = data.get("query", {}).get("pages", {})

            for page in pages.values():
                info = page.get("imageinfo", [])

                if not info:
                    continue

                image_url = info[0].get("thumburl")
                if not image_url:
                    continue

                image_data = request_url(image_url, timeout=35)

                # Rasm haqiqatan ochilishini tekshirish
                test_image = Image.open(BytesIO(image_data))
                test_image.verify()

                file_title = page.get("title", "").replace(" ", "_")
                commons_link = (
                    "https://commons.wikimedia.org/wiki/"
                    + urllib.parse.quote(file_title)
                )

                print("Surat topildi:", file_title)

                return image_data, commons_link

    except Exception as error:
        print("Wikimedia qidiruv xatosi:", error)

    return None, None


def load_font(size, bold=False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",

        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
        if bold else
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]

    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass

    return ImageFont.load_default()


def create_branded_image(image_data, title, category):
    """
    Topilgan suratni GLOBUS NEWS dizaynida bezaydi.
    """

    if image_data:
        image = Image.open(BytesIO(image_data)).convert("RGB")
    else:
        # Surat topilmasa zaxira fon
        image = Image.new("RGB", (1200, 675), "#17283D")

    # 1200x675 formatiga moslashtirish
    image = ImageEnhance.Color(image).enhance(0.9)
    image = ImageEnhance.Contrast(image).enhance(1.08)

    width, height = image.size
    ratio = max(1200 / width, 675 / height)

    image = image.resize((
        int(width * ratio),
        int(height * ratio)
    ))

    left = (image.width - 1200) // 2
    top = (image.height - 675) // 2

    image = image.crop((left, top, left + 1200, top + 675))

    # Pastki qismga qoramtir gradient
    overlay = Image.new("RGBA", (1200, 675), (0, 0, 0, 0))
    draw_overlay = ImageDraw.Draw(overlay)

    for y in range(300, 675):
        alpha = int(220 * (y - 300) / 375)
        draw_overlay.rectangle(
            (0, y, 1200, y + 1),
            fill=(5, 12, 22, alpha)
        )

    # Yuqoridagi brend tasmasi
    draw_overlay.rounded_rectangle(
        (40, 35, 390, 105),
        radius=18,
        fill=(8, 18, 30, 220)
    )

    image = Image.alpha_composite(
        image.convert("RGBA"),
        overlay
    )

    draw = ImageDraw.Draw(image)

    # Brend nomi
    draw.text(
        (65, 48),
        "GLOBUS NEWS",
        font=load_font(36, True),
        fill="#FFFFFF"
    )

    # Kategoriya
    draw.rounded_rectangle(
        (55, 440, 310, 490),
        radius=12,
        fill="#D6B66D"
    )

    draw.text(
        (75, 449),
        category,
        font=load_font(23, True),
        fill="#152238"
    )

    # Sarlavha qatorlarga bo'linadi
    font = load_font(39, True)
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

    y = 510

    for line in lines[:2]:
        draw.text(
            (58, y),
            line,
            font=font,
            fill="#FFFFFF",
            stroke_width=1,
            stroke_fill="#111111"
        )
        y += 52

    draw.text(
        (58, 635),
        "DUNYO XABARLARI",
        font=load_font(19, True),
        fill="#E7E7E7"
    )

    output = BytesIO()
    image.convert("RGB").save(output, format="JPEG", quality=88)
    output.seek(0)

    return output


def send_photo(image_data, caption):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    boundary = "----GlobusBoundary" + uuid.uuid4().hex

    body = BytesIO()

    def add_field(name, value):
        body.write(f"--{boundary}\r\n".encode())
        body.write(
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
        )
        body.write(str(value).encode())
        body.write(b"\r\n")

    add_field("chat_id", CHANNEL_ID)
    add_field("caption", caption)
    add_field("parse_mode", "HTML")

    body.write(f"--{boundary}\r\n".encode())
    body.write(
        b'Content-Disposition: form-data; name="photo"; filename="globus.jpg"\r\n'
    )
    body.write(b"Content-Type: image/jpeg\r\n\r\n")
    body.write(image_data.getvalue())
    body.write(b"\r\n")
    body.write(f"--{boundary}--\r\n".encode())

    request = urllib.request.Request(
        url,
        data=body.getvalue(),
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )

    result = json.loads(
        urllib.request.urlopen(request, timeout=60).read().decode()
    )

    if not result.get("ok"):
        raise Exception(str(result))


def send_message(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    data = urllib.parse.urlencode({
        "chat_id": CHANNEL_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true"
    }).encode()

    request = urllib.request.Request(url, data=data)

    result = json.loads(
        urllib.request.urlopen(request, timeout=30).read().decode()
    )

    if not result.get("ok"):
        raise Exception(str(result))


def load_posted():
    try:
        with open(POSTED_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except Exception:
        return []


def save_posted(posted):
    with open(POSTED_FILE, "w", encoding="utf-8") as file:
        json.dump(posted, file, ensure_ascii=False, indent=2)


def main():
    posted = load_posted()
    posted_set = set(posted)

    news_list = get_news()
    count = 0

    print("Topilgan yangiliklar:", len(news_list))

    for news in news_list:
        if count >= MAX_POSTS:
            break

        if news["link"] in posted_set:
            continue

        category = get_category(news["title"])

        title = html.escape(news["title"])
        description = html.escape(news["description"][:350])
        source = html.escape(news["source"])
        link = html.escape(news["link"], quote=True)

        image_data, commons_link = search_commons_image(
            news["title"],
            category
        )

        # Rasmni brend dizaynida tayyorlash
        branded_image = create_branded_image(
            image_data,
            news["title"],
            category
        )

        caption = (
            f"🌍 <b>GLOBUS NEWS</b>\n\n"
            f"📰 <b>{title}</b>\n\n"
            f"{description}\n\n"
            f"📌 Манба: {source}\n"
            f"🔗 <a href=\"{link}\">Батафсил</a>\n"
        )

        if commons_link:
            caption += (
                f"📷 <a href=\"{html.escape(commons_link, quote=True)}\">"
                f"Сурат манбаси</a>\n"
            )

        caption += "\n🌐 <b>GLOBUS NEWS — Дунё хабарлари</b>"

        try:
            send_photo(branded_image, caption)

            posted.append(news["link"])
            posted_set.add(news["link"])
            save_posted(posted)

            count += 1
            print("Rasmli yangilik joylandi:", news["title"])

        except Exception as error:
            print("Rasm yuborishda xato:", error)

            try:
                send_message(caption)

                posted.append(news["link"])
                posted_set.add(news["link"])
                save_posted(posted)

                count += 1
                print("Matnli yangilik joylandi:", news["title"])

            except Exception as text_error:
                print("Telegram xatosi:", text_error)

    print("Jami joylangan yangiliklar:", count)


if __name__ == "__main__":
    main()
