"""Generate the editable portfolio slides from one public activity list."""

from pathlib import Path
from unicodedata import east_asian_width
from urllib.parse import urlsplit

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt


ASSETS = Path(__file__).with_name("assets")
WHITE = RGBColor.from_string("FFFFFF")
INK = RGBColor.from_string("1A2523")
GRAY = RGBColor.from_string("53615E")
ACCENT = RGBColor.from_string("006255")
FONT = "나눔고딕"
WIDTH, HEIGHT = 1920, 1080
MARGIN = 120
TITLE, CORE, BODY, SMALL = 80, 68, 56, 31
FORBIDDEN_MARKS = str.maketrans({"·": ",", "—": " ", "–": " "})


def px(value):
    return Emu(round(value * 6350))


def clean_line(value):
    return " ".join(value.translate(FORBIDDEN_MARKS).split())


def shorten(value, width):
    """Keep an activity name on one line while preserving the full title in the notes."""
    text = clean_line(value)
    length = 0
    for index, char in enumerate(text):
        length += 2 if east_asian_width(char) in "WF" else 1
        if length > width:
            return text[:max(1, index - 1)].rstrip() + "…"
    return text


def set_font(run, size, color, bold):
    font = run.font
    font.name, font.size, font.bold = FONT, Pt(size / 2), bold
    font.color.rgb = color
    properties = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        element = properties.find(qn(tag))
        if element is None:
            element = properties.makeelement(qn(tag), {})
            properties.append(element)
        element.set("typeface", FONT)


def textbox(slide, role, x, y, width, value, size, color=INK, *,
            bold=False, align=PP_ALIGN.LEFT, link="", height=None):
    height = height or round(size * 1.6)
    textbox = slide.shapes.add_textbox(px(x), px(y), px(width), px(height))
    textbox.name = role
    frame = textbox.text_frame
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = MSO_ANCHOR.TOP
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.line_spacing = 1.1
    paragraph.space_after = Pt(0)
    run = paragraph.add_run()
    run.text = clean_line(value)
    if link:
        run.hyperlink.address = link
    set_font(run, size, color, bold)
    return textbox


def slide_page(deck, number=None, title="", *, right_image=False):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = WHITE
    if title:
        textbox(slide, "제목", MARGIN, MARGIN, 1150, title, TITLE, bold=True)
    if number:
        x, alignment = (MARGIN, PP_ALIGN.LEFT) if right_image else (WIDTH - MARGIN - 90, PP_ALIGN.RIGHT)
        textbox(slide, "쪽 번호", x, 1013, 90, str(number), 28, GRAY, align=alignment)
    return slide


def insert_picture(slide, filename, description, x, y, width, height):
    source = ASSETS / filename
    with Image.open(source) as image:
        image_width, image_height = image.size
    scale = min(width / image_width, height / image_height)
    display_width, display_height = round(image_width * scale), round(image_height * scale)
    top = y + (height - display_height) // 2
    left = x + (width - display_width) // 2
    picture = slide.shapes.add_picture(str(source), px(left), px(top), px(display_width), px(display_height))
    picture.name = f"사진 {description}"
    picture._pic.nvPicPr.cNvPr.set("descr", description)
    return left, top + display_height


def write_notes(slide, paragraphs, sources=(), pictures=()):
    notes = [*paragraphs]
    notes.extend(f"근거: {source}" for source in sources if source)
    notes.extend(f"사진: {picture}" for picture in pictures)
    slide.notes_slide.notes_text_frame.text = "\n\n".join(clean_line(note) for note in notes)


def activity_notes(activities, site):
    return [
        f"{item['title']}. {item['summary']} {item['url'] or f'{site}#{item['id']}'}"
        for item in activities[:4]
    ]


def set_hyperlink_color(deck):
    theme_part = deck.slide_masters[0].part.part_related_by(RELATIONSHIP_TYPE.THEME)
    theme = etree.fromstring(theme_part.blob)
    colors = theme.find(f"{qn('a:themeElements')}/{qn('a:clrScheme')}")
    for role in ("a:hlink", "a:folHlink"):
        colors.find(qn(role))[0].set("val", str(ACCENT))
    theme_part._blob = etree.tostring(theme, encoding="UTF-8", xml_declaration=True, standalone=True)


def make_presentation(profile, activities, destination):
    deck = Presentation()
    deck.slide_width, deck.slide_height = px(WIDTH), px(HEIGHT)
    set_hyperlink_color(deck)
    deck.core_properties.title = f"{profile['name']} 자기소개"
    deck.core_properties.subject = "개인 포트폴리오와 활동 기록"
    deck.core_properties.author = profile["name"]
    site = profile["site"]
    owner = profile["github"]
    github = f"https://github.com/{owner}"

    # Profile cover, following the hierarchy of the user's presentation reference.
    slide = slide_page(deck)
    textbox(slide, "라벨 분류", MARGIN, 242, 1300, "자기소개", 39, GRAY, bold=True)
    textbox(slide, "제목", MARGIN, 318, 1520, shorten(profile["name"], 22), 156, ACCENT, bold=True)
    textbox(slide, "받침", MARGIN, 573, 1390, "개인 프로젝트와 활동 기록", 60, bold=False)
    textbox(slide, "발표자", MARGIN, 691, 1390, f"@{owner}", 37, GRAY)
    write_notes(slide, [
        f"안녕하세요. GitHub에서 {profile['name']}라는 이름을 사용하고 있습니다.",
        "개인 포트폴리오를 소개하고, 새 활동을 남길 때 사이트와 발표자료를 함께 갱신하는 방법을 보여드리겠습니다.",
    ], [github])

    slide = slide_page(deck, 2, "개인 포트폴리오", right_image=True)
    textbox(slide, "라벨 분류", MARGIN, 360, 600, "공개 활동 모음", 44, ACCENT, bold=True)
    presentation_items = sorted(activities, key=lambda item: not item.get("pptPinned", False))
    for index, item in enumerate(presentation_items[:3]):
        target = item["url"] or f"{site}#{item['id']}"
        label = shorten(item.get("pptLabel", item["title"]), 30)
        textbox(slide, "받침", MARGIN, 460 + 112 * index, 830, label, BODY, GRAY,
                bold=index == 0, link=target)
    left, bottom = insert_picture(slide, "portfolio-initial.png", "포트폴리오 초기 웹사이트 미리보기", 965, 257, 835, 650)
    textbox(slide, "캡션", left, bottom + 15, 800, "초기 웹사이트 미리보기", SMALL, GRAY)
    write_notes(slide, [
        "초기 웹사이트 미리보기입니다. 공개 프로젝트와 학습 활동을 한 페이지에 모아 둘 수 있도록 구성했습니다.",
        "왼쪽에 소개할 활동을 모았습니다. 자세한 활동 내용과 주소는 아래에 있습니다.",
        *activity_notes(presentation_items, site),
    ], sources=["이 과제에서 생성한 포트폴리오의 로컬 미리보기"],
       pictures=["이 과제에서 만든 포트폴리오의 로컬 미리보기 화면"])

    # The short transition replaces repeated diagram cards with one statement.
    slide = slide_page(deck, 3, "활동 자동 갱신")
    textbox(slide, "핵심", MARGIN, 347, 1390, "활동 한 번 기록", CORE, ACCENT, bold=True)
    textbox(slide, "받침", MARGIN, 472, 1390, "웹사이트와 PPT 갱신", BODY, GRAY)
    textbox(slide, "받침", MARGIN, 584, 1390, "LinkedIn 초안 생성", BODY, GRAY)
    write_notes(slide, [
        "공개 GitHub 저장소에 portfolio 토픽을 붙이거나, 수업과 대회 같은 기록을 활동 목록에 추가합니다.",
        "GitHub Actions는 이 목록을 읽어 웹사이트와 자기소개 PPT를 다시 만들고 LinkedIn 게시글의 초안도 만듭니다.",
        "LinkedIn의 소개 문구와 게시글은 검토한 다음 직접 올립니다. 프로필 주소를 설정하면 웹사이트의 소개에서 해당 프로필을 열 수 있습니다.",
    ], [
        "https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site",
        "https://docs.github.com/en/rest/repos/repos#list-repositories-for-a-user",
    ])

    slide = slide_page(deck, 4, "공개 프로필")
    site_label = urlsplit(site).netloc + urlsplit(site).path.rstrip("/")
    links = [("GitHub", f"@{owner}", github), ("포트폴리오", site_label, site)]
    if profile.get("linkedin"):
        links.append(("LinkedIn", "프로필 보기", profile["linkedin"]))
    for index, (name, label, target) in enumerate(links):
        y = 318 + index * 147
        role, size, color = ("핵심", CORE, ACCENT) if index == 0 else ("받침", BODY, GRAY)
        textbox(slide, role, MARGIN, y, 560, name, size, color, bold=index == 0)
        textbox(slide, "라벨 주소", 665, y + (18 if index == 0 else 12), 1100,
                shorten(label, 57), 40, ACCENT, link=target)
    write_notes(slide, [
        "GitHub에서 공개 프로젝트를 볼 수 있습니다.",
        *(["링크를 누르면 LinkedIn 프로필도 열 수 있습니다."] if profile.get("linkedin") else []),
        "포트폴리오 링크는 과제에 사용한 GitHub Pages 주소입니다. 첫 배포가 완료되면 이 주소에서 최신 공개 활동과 자기소개 PPT를 확인할 수 있습니다.",
    ], [github, site, profile.get("linkedin")])

    deck.save(destination)
