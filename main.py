
import os
import json
import re
import html
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import uuid

from PIL import Image, ImageDraw, ImageFont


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


def get_category(title):
    text = title.lower()

    political = [
        "prezident", "hukumat", "siyosat", "saylov",
        "davlat", "parlament", "vazir", "дипломат",
        "президент", "ҳукумат", "сиёсат", "сайлов",
        "давлат", "парламент", "вазир"
    ]

    economic = [
        "iqtisod", "pul", "dollar", "bozor", "bank",
        "narx", "inflyatsiya", "savdo", "эконом",
        "доллар", "бозор", "банк", "нарх", "савдо"
    ]

    sport = [
        "sport", "futbol", "chempion", "gol",
        "спорт", "футбол", "чемпион", "гол"
    ]

    technology = [
        "texnologiya", "sun'iy intellekt", "robot",
        "internet", "texnika", "технология",
        "робот", "интернет", "сунъий интеллект"
    ]

    if any(word in text for word in political):
        return "SIYOSIY YANGILIK", (25, 45, 85), "WORLD POLITICS"

    if any(word in text for word in economic):
        return "IQTISODIY YANGILIK", (15, 75, 65), "GLOBAL ECONOMY"

    if any(word in text for word in sport):
        return "SPORT YANGILIGI", (110, 45, 30), "WORLD SPORT"

    if any(word in text for word in technology):
        return "TEXNOLOGIYA", (45, 35, 95), "FUTURE TECHNOLOGY"

    return "JAHON YANGILIKLARI", (30, 45, 65), "WORLD NEWS"


def create_news_image(news):
    width, height = 1200, 675

    category, color, symbol = get_category(news["title"])

    image = Image.new("RGB", (width, height), color)
    draw = ImageDraw.Draw(image)

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    bold_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

    title_font = ImageFont.truetype(bold_path, 43)
    label_font = ImageFont.truetype(bold_path, 28)
    small_font = ImageFont.truetype(font_path, 22)

    # Globus dizayni
    draw.rectangle((0, 0, width, 12), fill=(220, 175, 65))

    draw.ellipse(
        (850, 90, 1330, 570),
        outline=(90, 115, 145),
        width=5
    )

    draw.ellipse(
        (930, 170, 1250, 490),
        outline=(90, 115, 145),
        width=3
    )

    draw.ellipse(
        (1010, 250, 1170, 410),
        fill=(220, 175, 65)
    )

    draw.text(
        (65, 55),
        "GLOBUS NEWS",
        font=label_font,
        fill="white"
    )

    draw.text(
        (65, 125),
        category,
        font=small_font,
        fill=(240, 195, 85)
    )

    draw.line(
        (65, 175, 750, 175),
        fill=(130, 150, 175),
        width=2
    )

    # Sarlavhani qatorlarga ajratish
    words = news["title"].split()
    lines = []
    current = ""

    for word in words:
        test = (current + " " + word).strip()

        if draw.textlength(test, font=title_font) <= 760:
            current = test
        else:
            if current:
                lines.append(current)
            current = word

    if current:
        lines.append(current)

    y = 225

    for line in lines[:5]:
        draw.text(
            (65, y),
            line,
            font=title_font,
            fill="white"
        )
        y += 65

    draw.text(
        (65, 610),
        symbol,
        font=small_font,
        fill=(200, 210, 225)
    )

    draw.text(
        (1000, 610),
        "WORLD NEWS",
        font=small_font,
        fill="white"
    )

    filename = "news_image.jpg"
    image.save(filename, quality=92)

    return filename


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
        raise RuntimeError(str(result))


def send_photo_file(filename, caption):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"

    boundary = uuid.uuid4().hex
    body = b""

    fields = {
        "chat_id": CHANNEL_ID,
        "caption": caption,
        "parse_mode": "HTML"
    }

    for name, value in fields.items():
        body += f"--{boundary}\r\n".encode()
        body += (
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
        ).encode()
        body += str(value).encode("utf-8")
        body += b"\r\n"

    with open(filename, "rb") as file:
        photo = file.read()

    body += f"--{boundary}\r\n".encode()
    body += (
        'Content-Disposition: form-data; name="photo"; '
        'filename="globus_news.jpg"\r\n'
    ).encode()
    body += b"Content-Type: image/jpeg\r\n\r\n"
    body += photo
    body += b"\r\n"
    body += f"--{boundary}--\r\n".encode()

    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError(str(result))


def send_original_news(news, message):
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

    request = urllib.request.Request(
        url,
        data=urllib.parse.urlencode(data).encode()
    )

    with urllib.request.urlopen(request, timeout=40) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError(str(result))


def send_news(news, message):
    try:
        filename = create_news_image(news)
        send_photo_file(filename, message[:1000])
        print("GLOBUS NEWS rasmi yaratildi va yuborildi")

    except Exception as error:
        print("Rasm yaratishda yoki yuborishda xato:", error)
        print("Zaxira usul ishga tushmoqda")

        send_original_news(news, message)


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

        safe_title = html.escape(news["title"][:180])
        safe_description = html.escape(news["description"][:250])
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
