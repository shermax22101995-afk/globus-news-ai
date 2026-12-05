
import os
import json
import re
import html
import uuid
import random
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
CHANNEL_ID = os.environ["CHANNEL_ID"].strip()

MAX_POSTS = 15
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

# Har bir yo'nalish uchun alohida ranglar
THEMES = {
    "СИЁСАТ": [
        ("#101C36", "#263F68", "#D7B66D"),
        ("#18233D", "#344D70", "#E4C47C"),
        ("#111827", "#31445E", "#C9A96E")
    ],
    "ИҚТИСОДИЁТ": [
        ("#102D2A", "#17665A", "#E5C66E"),
        ("#163B35", "#267568", "#C8E0A0"),
        ("#102E38", "#236477", "#E9C46A")
    ],
    "СПОРТ": [
        ("#142C24", "#27734A", "#F5D76E"),
        ("#172D40", "#26718A", "#F1C75B"),
        ("#252044", "#574A91", "#F2D078")
    ],
    "ТЕХНОЛОГИЯ": [
        ("#171936", "#343B78", "#69D9E8"),
        ("#101F35", "#245B83", "#8AE3D4"),
        ("#211A3D", "#51428B", "#A5D8F3")
    ],
    "ЖАҲОН": [
        ("#17283D", "#315777", "#E6C77A"),
        ("#142B3B", "#286276", "#D8E6E8"),
        ("#20243D", "#46547A", "#E6C77A")
    ]
}


def clean_text(value):
    if not value:
        return ""
    value = html.unescape(value)
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def get_tag(element, name):
    for child in element.iter():
        if child.tag.lower().endswith(name.lower()):
            return child
    return None


def get_news():
    all_news = []

    for feed in FEEDS:
        try:
            request = urllib.request.Request(
                feed["url"],
                headers={"User-Agent": "Mozilla/5.0"}
            )

            with urllib.request.urlopen(request, timeout=20) as response:
                root = ET.fromstring(response.read())

            items = [
                item for item in root.iter()
                if item.tag.lower().endswith("item") or
                item.tag.lower().endswith("entry")
            ]

            for item in items:
                title_tag = get_tag(item, "title")
                link_tag = get_tag(item, "link")
                desc_tag = get_tag(item, "description")

                title = clean_text(
                    title_tag.text if title_tag is not None else ""
                )

                if link_tag is not None:
                    link = (
                        link_tag.attrib.get("href")
                        or link_tag.text
                        or ""
                    )
                else:
                    link = ""

                link = link.strip()

                description = clean_text(
                    desc_tag.text if desc_tag is not None else ""
                )

                if not title or not link:
                    continue

                all_news.append({
                    "title": title,
                    "description": description,
                    "link": link,
                    "source": feed["source"]
                })

        except Exception as error:
            print("RSS xatosi:", feed["source"], error)

    return all_news


def get_category(title):
    text = title.lower()

    categories = {
        "СИЁСАТ": [
            "президент", "ҳукумат", "парламент", "вазир",
            "сиёсат", "сайлов", "дипломат", "давлат раҳбари",
            "шартнома", "санкция", "уруш", "музокара",
            "president", "government", "election", "minister"
        ],
        "ИҚТИСОДИЁТ": [
            "иқтисод", "доллар", "сўм", "инфляция", "банк",
            "бизнес", "нарх", "савдо", "инвестиция", "бозор",
            "акция", "иқтисодий", "экспорт", "импорт",
            "economy", "market", "bank", "business", "price"
        ],
        "СПОРТ": [
            "футбол", "спорт", "чемпион", "ўйин", "мусобақа",
            "терма жамоа", "гол", "тренер", "олимпиада",
            "бокс", "теннис", "football", "sport", "match"
        ],
        "ТЕХНОЛОГИЯ": [
            "технология", "сунъий интеллект", "робот",
            "компьютер", "смартфон", "интернет", "илова",
            "кибер", "нейротармоқ", "ai", "technology",
            "artificial intelligence", "google", "apple"
        ]
    }

    for category, keywords in categories.items():
        if any(word in text for word in keywords):
            return category

    return "ЖАҲОН"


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


def draw_background(draw, category, color1, color2, accent):
    draw.rectangle((0, 0, 1200, 675), fill=color1)

    # O'ng tomonda dekorativ yorug'lik shakllari
    draw.ellipse((720, -180, 1320, 420), fill=color2)
    draw.ellipse((830, 280, 1300, 750), fill=color1)

    if category == "СИЁСАТ":
        # Parlament binosi
        draw.rectangle((820, 350, 1110, 510), fill="#D8DCE3")
        draw.polygon(
            [(790, 350), (965, 235), (1140, 350)],
            fill=accent
        )
        draw.rectangle((790, 340, 1140, 365), fill="#F0E7D1")

        for x in range(830, 1100, 55):
            draw.rectangle((x, 375, x + 22, 495), fill="#52647B")
            draw.polygon(
                [(x - 8, 375), (x + 11, 345), (x + 30, 375)],
                fill="#E7E0D1"
            )

        draw.rectangle((780, 510, 1150, 530), fill=accent)

    elif category == "ИҚТИСОДИЁТ":
        # O'suvchi moliyaviy grafik
        draw.line(
            [(760, 490), (820, 430), (880, 455),
             (945, 350), (1010, 375), (1100, 250)],
            fill=accent,
            width=13,
            joint="curve"
        )

        for x, height in [(790, 100), (870, 160), (950, 220), (1030, 290)]:
            draw.rounded_rectangle(
                (x, 520 - height, x + 38, 520),
                radius=8,
                fill="#A8D6C6"
            )

        draw.ellipse((970, 120, 1110, 260), outline=accent, width=12)
        draw.text((1000, 155), "$", font=load_font(80, True), fill=accent)

    elif category == "СПОРТ":
        # Stadion va futbol to'pi
        draw.polygon(
            [(730, 430), (1180, 430), (1100, 590), (800, 590)],
            fill="#287A4C"
        )
        draw.line((950, 430, 950, 590), fill="#E5F1E8", width=5)
        draw.ellipse((870, 460, 1030, 620), outline="#E5F1E8", width=5)

        draw.ellipse((930, 240, 1090, 400), fill="#F5F5F0")
        draw.polygon(
            [(990, 270), (1025, 285), (1015, 325),
             (975, 325), (960, 290)],
            fill="#202A35"
        )
        draw.line((990, 270, 960, 290), fill="#202A35", width=8)
        draw.line((1025, 285, 1065, 270), fill="#202A35", width=8)
        draw.line((1015, 325, 1040, 365), fill="#202A35", width=8)

    elif category == "ТЕХНОЛОГИЯ":
        # Mikrosxema va robot ko'zi
        draw.rounded_rectangle(
            (825, 240, 1090, 490),
            radius=35,
            fill="#222B58",
            outline=accent,
            width=8
        )
        draw.rounded_rectangle(
            (875, 295, 1040, 430),
            radius=20,
            fill="#11182D",
            outline="#8AE3E8",
            width=5
        )
        draw.ellipse((910, 330, 970, 390), fill=accent)
        draw.ellipse((985, 330, 1045, 390), fill="#8AE3E8")

        for x in range(850, 1070, 45):
            draw.line((x, 205, x, 240), fill=accent, width=7)
            draw.line((x, 490, x, 525), fill=accent, width=7)

        for y in range(270, 470, 45):
            draw.line((790, y, 825, y), fill=accent, width=7)
            draw.line((1090, y, 1125, y), fill=accent, width=7)

    else:
        # Yer shari va globus
        draw.ellipse(
            (800, 190, 1120, 510),
            fill="#1B6680",
            outline="#A7DCE6",
            width=8
        )
        draw.arc((835, 190, 1085, 510), 0, 360, fill="#B9E3E8", width=5)
        draw.arc((800, 260, 1120, 440), 0, 360, fill="#B9E3E8", width=5)
        draw.arc((850, 190, 1070, 510), 90, 270, fill="#B9E3E8", width=5)

        # Xarita nuqtalari
        for x, y in [(900, 280), (1010, 330), (950, 410), (1050, 250)]:
            draw.ellipse((x, y, x + 18, y + 18), fill=accent)


def create_news_image(news):
    category = get_category(news["title"])
    color1, color2, accent = random.choice(THEMES[category])

    image = Image.new("RGB", (1200, 675), color1)
    draw = ImageDraw.Draw(image)

    draw_background(draw, category, color1, color2, accent)

    # Chap tomonda matn uchun qoramtir panel
    draw.rounded_rectangle(
        (45, 45, 720, 625),
        radius=28,
        fill="#101722"
    )

    # Brend
    draw.text(
        (85, 75),
        "GLOBUS NEWS",
        font=load_font(38, True),
        fill="#FFFFFF"
    )

    draw.rectangle((85, 135, 300, 143), fill=accent)

    # Kategoriya
    draw.rounded_rectangle(
        (85, 175, 330, 225),
        radius=15,
        fill=accent
    )

    draw.text(
        (105, 184),
        category,
        font=load_font(23, True),
        fill="#111827"
    )

    # Sarlavhani qatorlarga ajratish
    title = news["title"]
    font = load_font(43, True)

    words = title.split()
    lines = []
    current = ""

    for word in words:
        test = (current + " " + word).strip()

        if draw.textbbox((0, 0), test, font=font)[2] > 580:
            if current:
                lines.append(current)
            current = word
        else:
            current = test

    if current:
        lines.append(current)

    # Juda uzun sarlavhani qisqartirish
    lines = lines[:6]

    y = 265
    for line in lines:
        draw.text((85, y), line, font=font, fill="#FFFFFF")
        y += 57

    # Pastki qism
    draw.rectangle((85, 570, 650, 573), fill=accent)

    draw.text(
        (85, 585),
        "DUNYO XABARLARI",
        font=load_font(20, True),
        fill="#C7D2E0"
    )

    # Rasmni xotirada saqlash
    output = BytesIO()
    image.save(output, format="JPEG", quality=90)
    output.seek(0)

    return output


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
        result = json.loads(response.read().decode())

    if not result.get("ok"):
        raise Exception(str(result))


def send_photo(image_data, caption):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"

    boundary = "----WebKitFormBoundary" + uuid.uuid4().hex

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
        b'Content-Disposition: form-data; name="photo"; filename="news.jpg"\r\n'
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

    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read().decode())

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

    for news in news_list:
        if count >= MAX_POSTS:
            break

        if news["link"] in posted_set:
            continue

        title = html.escape(news["title"])
        description = html.escape(news["description"][:500])
        source = html.escape(news["source"])
        link = html.escape(news["link"], quote=True)

        message = (
            f"🌍 <b>GLOBUS NEWS</b>\n\n"
            f"📰 <b>{title}</b>\n\n"
            f"{description}\n\n"
            f"📌 Манба: {source}\n"
            f"🔗 <a href=\"{link}\">Батафсил</a>\n\n"
            f"🌐 <b>GLOBUS NEWS — Дунё хабарлари</b>"
        )

        try:
            image = create_news_image(news)
            send_photo(image, message)

            posted.append(news["link"])
            posted_set.add(news["link"])
            save_posted(posted)

            count += 1
            print("Joylandi:", news["title"])

        except Exception as error:
            print("Rasmli post xatosi:", error)

            try:
                send_telegram(message)

                posted.append(news["link"])
                posted_set.add(news["link"])
                save_posted(posted)

                count += 1
                print("Matnli post joylandi:", news["title"])

            except Exception as text_error:
                print("Telegram xatosi:", text_error)

    print("Jami joylangan yangiliklar:", count)


if __name__ == "__main__":
    main()
