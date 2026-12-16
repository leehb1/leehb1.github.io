"""Assemble the public site and LinkedIn copy from one activity list."""

import argparse
from base64 import b64encode
from datetime import date, datetime
from html import escape
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from xml.etree.ElementTree import Element, SubElement, tostring


ROOT = Path(__file__).resolve().parents[1]
SITE_SECTIONS = (
    ("education", "학력"),
    ("certifications", "자격증"),
    ("projects", "프로젝트"),
    ("awards", "수상"),
)
OTHER_CATEGORIES = ("학습", "교육", "대회", "기타")
CATEGORIES = tuple(title for _, title in SITE_SECTIONS) + OTHER_CATEGORIES
TOPIC = "portfolio"
KOREA = ZoneInfo("Asia/Seoul")
SITE_INTRO = "명지대 컴퓨터공학과 · CTF와 보안 공부"
SITE_RECORD_LINKS = {
    "lisathon-adapt-2026": (("대회 공식 안내", "https://schlisa.org/"),),
}
SITE_FONTS = (("Manrope", "Manrope.woff2", "Manrope-OFL.txt", "200 800"),
              ("SUIT", "SUIT-Variable.woff2", "SUIT-OFL.txt", "100 900"))


def read_json(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def web_url(value):
    value = value.strip()
    if not value:
        return ""
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError(f"공개 링크는 인증 정보가 없는 HTTPS 주소여야 합니다. {value!r}")
    return value


def published_link(label, value):
    """A human-readable label and an explicitly supplied public HTTPS location."""
    if not isinstance(label, str) or not label.strip() or not isinstance(value, str):
        raise ValueError("자료 링크에는 이름과 공개 HTTPS 주소를 입력하세요.")
    href = web_url(value)
    if not href or any(ch.isspace() or ord(ch) < 32 or ch in '\\<>' for ch in href):
        raise ValueError("자료 링크에는 이름과 공개 HTTPS 주소를 입력하세요.")
    return label.strip(), href


def link_key(href):
    parts = urlsplit(href)
    return parts.scheme, parts.netloc.casefold(), parts.path.rstrip("/"), parts.query, parts.fragment


def site_links(item):
    """Keep link text specific and show each destination only once per entry."""
    candidates = list(item.get("siteLinks", ()))
    feature = item.get("portfolioFeature", {})
    if feature.get("evidenceUrl"):
        candidates.insert(0, (feature["evidenceLabel"], feature["evidenceUrl"]))
    candidates.extend(SITE_RECORD_LINKS.get(item["id"], ()))
    links = {}
    for label, href in candidates:
        links.setdefault(link_key(href), (label, href))
    return links


def record_title(item, links):
    title = escape(item["title"])
    if item["id"] == "lisathon-adapt-2026" and title.endswith(" 최우수상"):
        title = title.removesuffix(" 최우수상") + ' <strong>최우수상</strong>'
    if item["url"] and link_key(item["url"]) not in links:
        title = f'<a href="{escape(item["url"])}">{title}</a>'
    return title


def record_link_html(links):
    return [f'<a href="{escape(href)}">{escape(label)}</a>' for label, href in links.values()]


def clean_activity(item):
    item = dict(item)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", item["id"]):
        raise ValueError(f"활동 id는 소문자, 숫자, 하이픈을 사용하세요. {item['id']!r}")
    if item["category"] not in CATEGORIES:
        raise ValueError(f"지원하지 않는 활동 분류입니다. {item['category']!r}")
    if not item["title"].strip() or not item["summary"].strip():
        raise ValueError(f"활동 제목과 요약을 입력하세요. {item['id']}")
    item["date"] = date.fromisoformat(item["date"]).isoformat() if item.get("date") else ""
    item["url"] = web_url(item.get("url", ""))
    item["tags"] = item.get("tags", [])
    extra = item.get("siteLinks", [])
    if not isinstance(extra, list) or any(not isinstance(link, dict) for link in extra):
        raise ValueError(f"자료 링크 목록을 확인하세요. {item['id']}")
    item["siteLinks"] = [published_link(link.get("label"), link.get("url")) for link in extra]
    if "portfolioFeature" in item:
        feature = item["portfolioFeature"]
        if item["category"] != "프로젝트" or not isinstance(feature, dict):
            raise ValueError(f"대표 프로젝트 설정을 확인하세요. {item['id']}")
        role, result = (feature.get(key) for key in ("role", "result"))
        if not all(isinstance(value, str) and value.strip() for value in (role, result)):
            raise ValueError(f"대표 프로젝트에는 역할과 결과를 입력하세요. {item['id']}")
        item["portfolioFeature"] = {"role": role.strip(), "result": result.strip()}
        if "evidenceUrl" in feature or "evidenceLabel" in feature:
            label, href = published_link(feature.get("evidenceLabel", "근거 자료 보기"),
                                         feature.get("evidenceUrl"))
            item["portfolioFeature"].update(evidenceUrl=href, evidenceLabel=label)
    return item


def github_repositories(owner):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "github-pages-portfolio",
    }
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"

    page = 1
    while True:
        url = f"https://api.github.com/users/{owner}/repos?type=owner&per_page=100&page={page}"
        with urlopen(Request(url, headers=headers), timeout=25) as response:
            results = json.load(response)
        if not isinstance(results, list):
            raise ValueError("GitHub API가 저장소 목록을 반환하지 않았습니다.")
        yield from results
        if len(results) < 100:
            break
        page += 1


def github_activity(owner, repo, overrides):
    name = repo["name"]
    pushed = repo.get("pushed_at")
    tags = [repo["language"]] if repo.get("language") else []
    tags.extend(topic for topic in repo.get("topics", []) if topic != TOPIC)
    identifier = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "repo"
    if repo.get("id"):
        identifier = f"{identifier}-{repo['id']}"
    return {
        "id": f"github-{identifier}",
        "title": overrides.get("title", name),
        "category": overrides.get("category", "프로젝트"),
        "date": datetime.fromisoformat(pushed.replace("Z", "+00:00")).astimezone(KOREA).date().isoformat() if pushed else "",
        "summary": overrides.get("summary", repo.get("description") or f"{name} 공개 GitHub 저장소입니다."),
        "url": f"https://github.com/{owner}/{name}",
        "tags": overrides.get("tags", tags[:4]),
        **{key: overrides[key] for key in ("siteLinks", "portfolioFeature") if key in overrides},
    }


def github_activities(profile, offline):
    owner = profile["github"]
    selected = profile.get("githubProjects", {})
    excluded = {f"{owner}.github.io".casefold(), profile["githubPagesRepository"].casefold()}
    if offline:
        for name, overrides in selected.items():
            yield github_activity(owner, {"name": name}, overrides)
        return

    for repo in github_repositories(owner):
        name = repo["name"]
        if repo.get("private") or repo.get("fork") or repo.get("archived"):
            continue
        if repo["owner"]["login"].casefold() != owner.casefold() or name.casefold() in excluded:
            continue
        if name in selected or TOPIC in repo.get("topics", []):
            yield github_activity(owner, repo, selected.get(name, {}))


def activity_list(profile, offline):
    manual = read_json("activities.json")
    entries = [clean_activity(item) for item in [*manual, *github_activities(profile, offline)]]
    ids = [item["id"] for item in entries]
    if len(set(ids)) != len(ids):
        raise ValueError("중복된 활동 id가 있습니다.")
    manual_urls = {web_url(item.get("url", "")).rstrip("/").casefold() for item in manual}
    entries = [
        item for index, item in enumerate(entries)
        if index < len(manual) or item["url"].rstrip("/").casefold() not in manual_urls
    ]
    return sorted(entries, key=lambda item: item["date"], reverse=True)


def activity_row(item, *, show_category=False, heading="h3"):
    links = site_links(item)
    title = record_title(item, links)
    day = item["date"]
    meta = []
    if day:
        meta.append(f'<time datetime="{day}">{day.replace("-", ".")}</time>')
    if show_category and item["category"] != "기타":
        meta.append(f'<span>{escape(item["category"])}</span>')
    meta.extend(record_link_html(links))
    text = f"{item['title']} {item['summary']}".casefold()
    tags = ", ".join(escape(tag) for tag in item["tags"] if tag.casefold() not in text)
    if tags:
        meta.append(f"<span>{tags}</span>")
    meta_html = f'<div class="meta">{"".join(meta)}</div>' if meta else ""
    return f"""
          <li class="activity" id="{escape(item['id'])}">
            <{heading}>{title}</{heading}>
            <p>{escape(item['summary'])}</p>
            {meta_html}
          </li>"""


# Number shown up front; anything older is grouped in the archive.
FEATURE_SECTIONS = ("awards", "projects")
PROFILE_SECTIONS = ("education", "other-activities", "certifications")
FRONT_LIMIT = {"awards": 1, "projects": 3, "education": 2,
               "other-activities": 2, "certifications": 3}


def font_page_assets():
    """Bundle the licensed local webfonts in the standalone HTML; no runtime CDN."""
    directory = ROOT / "site" / "fonts"
    faces, notices = [], []
    for name, filename, notice, weights in SITE_FONTS:
        encoded = b64encode((directory / filename).read_bytes()).decode("ascii")
        faces.append(
            f'@font-face {{font-family:"{name}";font-style:normal;font-weight:{weights};'
            f'font-display:swap;src:url(data:font/woff2;base64,{encoded}) format("woff2");}}'
        )
        notices.append((directory / notice).read_text(encoding="utf-8").strip())
    return "\n".join(faces), "\n\n".join(notices).replace("-->", "--&gt;")


def featured_row(item):
    feature = item["portfolioFeature"]
    links = site_links(item)
    title = record_title(item, links)
    anchors = "".join(record_link_html(links))
    materials = f'<div class="meta work-links">{anchors}</div>' if anchors else ""
    return f"""
          <article class="featured" id="{escape(item['id'])}">
            <h3>{title}</h3>
            <p>{escape(item['summary'])}</p>
            <dl>
              <dt>역할</dt><dd>{escape(feature['role'])}</dd>
              <dt>결과</dt><dd>{escape(feature['result'])}</dd>
            </dl>
            {materials}
          </article>"""


def make_site(profile, entries):
    categories = dict(SITE_SECTIONS)
    categories["other-activities"] = "활동"
    groups = {anchor: [item for item in entries
                       if item["category"] in (OTHER_CATEGORIES if anchor == "other-activities"
                                               else (label,))]
              for anchor, label in categories.items()}
    featured = next((item for item in groups["projects"] if "portfolioFeature" in item), None)
    if featured:
        groups["projects"] = [featured] + [item for item in groups["projects"] if item is not featured]
    hidden = {anchor: items[FRONT_LIMIT[anchor]:] for anchor, items in groups.items()
              if len(items) > FRONT_LIMIT[anchor]}

    def section(anchor):
        items = groups[anchor]
        if not items:
            return ""
        label = categories[anchor]
        first = items[:FRONT_LIMIT[anchor]]
        primary = ""
        other_heading = ""
        if anchor == "projects" and featured:
            primary = featured_row(first[0])
            first = first[1:]
            label = "대표 프로젝트"
            if first:
                other_heading = '<h3 class="other-label">그 외 프로젝트</h3>'
        rows = "".join(activity_row(item, show_category=anchor == "other-activities",
                                    heading="h4" if other_heading else "h3") for item in first)
        listing = f'{other_heading}<ul>{rows}</ul>' if rows else ""
        older = f'<p class="more"><a href="#past-{anchor}">{categories[anchor]} 더 보기 ({len(hidden[anchor])}건) <span aria-hidden="true">↓</span></a></p>' if anchor in hidden else ""
        return f"""
        <section id="{anchor}" aria-labelledby="{anchor}-title">
          <h2 id="{anchor}-title">{label}</h2>
          {primary}
          {listing}
          {older}
        </section>"""

    def archive_group(anchor, items):
        years = {}
        for item in items:
            years.setdefault(item["date"][:4] or "날짜 없음", []).append(item)
        blocks = []
        for year, grouped in years.items():
            rows = "".join(activity_row(item, show_category=anchor == "other-activities",
                                        heading="h5") for item in grouped)
            blocks.append(f"""
            <div class="period">
              <h4>{year}</h4>
              <ul>{rows}
              </ul>
            </div>""")
        label = "그 외 프로젝트" if anchor == "projects" and featured else categories[anchor]
        return f"""
          <section class="archive-group" id="past-{anchor}" aria-labelledby="past-{anchor}-title">
            <h3 id="past-{anchor}-title">{label} <span>{len(items)}건</span></h3>
            {"".join(blocks)}
          </section>"""

    order = [anchor for anchor in (*FEATURE_SECTIONS, *PROFILE_SECTIONS) if anchor in hidden]
    archive = ""
    if order:
        links = "".join(f'<a href="#past-{anchor}">{categories[anchor]}</a>' for anchor in order)
        contents = "".join(archive_group(anchor, hidden[anchor]) for anchor in order)
        archive = f"""
      <section class="archive" id="archive" aria-labelledby="archive-title">
        <div class="archive-head">
          <h2 id="archive-title">기록 더 보기</h2>
          <nav aria-label="추가 기록 분류">{links}</nav>
        </div>
        {contents}
        <p class="more"><a href="#main">맨 위로 <span aria-hidden="true">↑</span></a></p>
      </section>"""

    fonts, notices = font_page_assets()
    website = {
        "CSS": fonts + "\n" + (ROOT / "site" / "style.css").read_text(encoding="utf-8"),
        "FONT_NOTICES": notices,
        "NAME": escape(profile["name"]),
        "DESCRIPTION": escape(SITE_INTRO),
        "GITHUB": f"https://github.com/{profile['github']}",
        "LINKEDIN": f'<a href="{escape(profile["linkedin"])}">LinkedIn</a>' if profile["linkedin"] else "",
        "BLOG": f'<a href="{escape(profile["blog"])}">Tistory</a>' if profile.get("blog") else "",
        "FEATURES": "".join(section(anchor) for anchor in FEATURE_SECTIONS),
        "RECORDS": "".join(section(anchor) for anchor in PROFILE_SECTIONS),
        "ARCHIVE": archive,
    }
    template = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    return re.sub(r"@@([A-Z_]+)@@", lambda match: website[match[1]], template)


def make_linkedin_copy(profile, entries):
    site = profile["site"]
    posts = []
    for item in entries[:8]:
        target = item["url"] or f"{site}#{item['id']}"
        posts.append(f"{item['title']}\n\n{item['summary']}\n\n{target}")

    intro = [f"포트폴리오: {site}", f"GitHub: https://github.com/{profile['github']}"]
    if profile.get("blog"):
        intro.append(f"Tistory: {profile['blog']}")
    if profile["about"]:
        intro.insert(0, profile["about"] + "\n")

    sections = [
        "LinkedIn 프로필 · 붙여 넣을 문구",
        f"헤드라인\n{profile['headline']}",
        "소개\n" + "\n".join(intro),
        f"프로젝트 항목\n이름: 개인 포트폴리오\n"
        f"설명: 학습 기록과 공개 프로젝트를 확인할 수 있습니다.\n링크: {site}",
    ]
    if posts:
        sections.append("활동 게시글 초안\n\n" + "\n\n────────────\n\n".join(posts))
    return "\n\n━━━━━━━━━━━━\n\n".join(sections) + "\n"



def make_linkedin_feed(profile, entries):
    """Expose only activities explicitly selected for LinkedIn publication."""
    rss = Element("rss", version="2.0")
    channel = SubElement(rss, "channel")
    SubElement(channel, "title").text = f"{profile['name']} — LinkedIn portfolio updates"
    SubElement(channel, "link").text = profile["site"]
    SubElement(channel, "description").text = "Portfolio activities selected for LinkedIn."
    for activity in entries:
        if activity.get("linkedinPublish") is not True:
            continue
        item = SubElement(channel, "item")
        permalink = f"{profile['site']}#{activity['id']}"
        SubElement(item, "title").text = activity["title"]
        SubElement(item, "description").text = activity["summary"]
        SubElement(item, "link").text = permalink
        SubElement(item, "guid", isPermaLink="true").text = permalink
    return tostring(rss, encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="검증된 초기 목록으로 로컬 미리보기 생성")
    parser.add_argument("--site-url", help="배포 사이트 주소. 기본값은 설정한 저장소의 GitHub Pages 주소입니다.")
    args = parser.parse_args()

    profile = read_json("profile.json")
    owner = profile["github"]
    if not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?", owner):
        raise ValueError("유효한 GitHub 아이디를 data/profile.json에 입력하세요.")
    profile["linkedin"] = web_url(profile.get("linkedin", ""))
    profile["blog"] = web_url(profile.get("blog", ""))
    personal_repository = f"{owner.lower()}.github.io"
    repository = profile.setdefault("githubPagesRepository", personal_repository)
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", repository) or repository in (".", ".."):
        raise ValueError("유효한 Pages 저장소 이름을 data/profile.json에 입력하세요.")
    suffix = "" if repository.casefold() == personal_repository else f"/{repository}"
    profile["site"] = web_url(args.site_url or f"https://{personal_repository}{suffix}/").rstrip("/") + "/"
    entries = activity_list(profile, args.offline)

    dist, build = ROOT / "dist", ROOT / "build"
    dist.mkdir(exist_ok=True)
    build.mkdir(exist_ok=True)
    (dist / "index.html").write_text(make_site(profile, entries), encoding="utf-8")
    (dist / "linkedin-feed.xml").write_bytes(make_linkedin_feed(profile, entries))
    (build / "linkedin-copy.txt").write_text(make_linkedin_copy(profile, entries), encoding="utf-8")
    print(f"{len(entries)}개 활동으로 사이트와 LinkedIn 문구를 생성했습니다.")


if __name__ == "__main__":
    main()
