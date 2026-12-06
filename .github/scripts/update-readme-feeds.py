#!/usr/bin/env python3
"""Refresh the README blog and YouTube lists from their feeds.

Blog: the newest posts from the grzeti.ch RSS feed.
YouTube: the newest long-form uploads from the @EdGrzetich channel.

Each list is updated on its own. If one feed can't be read, that list
keeps what it already shows and the other list still updates.
"""

from __future__ import annotations

import email.utils
import html
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BLOG_FEED = "https://grzeti.ch/feed.xml"
# UULF + the channel ID without its leading "UC" is the channel's long-form
# uploads playlist, so Shorts stay out of the table.
YOUTUBE_FEED = (
    "https://www.youtube.com/feeds/videos.xml?playlist_id=UULFbvbdIxlG212vjJ3vIQb5Qg"
)
MAX_POSTS = 3
MAX_VIDEOS = 3
README = Path("README.md")
BLOG_START = "<!-- BLOG-POST-LIST:START -->"
BLOG_END = "<!-- BLOG-POST-LIST:END -->"
YT_START = "<!-- YOUTUBE-VIDEOS-LIST:START -->"
YT_END = "<!-- YOUTUBE-VIDEOS-LIST:END -->"
ATOM = {"atom": "http://www.w3.org/2005/Atom"}
YT = {"yt": "http://www.youtube.com/xml/schemas/2015"}
USER_AGENT = "grzetich-profile-readme-feeds/1.0"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def replace_block(text: str, start: str, end: str, inner: str) -> str:
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise SystemExit(f"{start} markers missing or unbalanced in README.md")
    return text[: text.index(start)] + inner + text[text.index(end) + len(end) :]


def blog_posts(payload: bytes) -> list[tuple[str, str]]:
    root = ET.fromstring(payload)
    items = []
    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not (title and link.startswith("https://")):
            continue
        try:
            stamp = email.utils.parsedate_to_datetime(item.findtext("pubDate") or "").timestamp()
        except (TypeError, ValueError):
            stamp = 0.0
        items.append((stamp, title, link))
    items.sort(key=lambda row: row[0], reverse=True)
    return [(title, link) for _, title, link in items[:MAX_POSTS]]


def youtube_videos(payload: bytes) -> list[tuple[str, str]]:
    root = ET.fromstring(payload)
    videos = []
    for entry in root.findall("atom:entry", ATOM):
        title = (entry.findtext("atom:title", default="", namespaces=ATOM) or "").strip()
        video_id = (entry.findtext("yt:videoId", default="", namespaces=YT) or "").strip()
        if title and video_id:
            videos.append((title, video_id))
        if len(videos) >= MAX_VIDEOS:
            break
    return videos


def render_blog(posts: list[tuple[str, str]]) -> str:
    lines = [BLOG_START]
    for title, link in posts:
        lines.append(f"- [{html.escape(title, quote=False)}]({html.escape(link, quote=True)})")
    lines.append(BLOG_END)
    return "\n".join(lines)


def render_videos(videos: list[tuple[str, str]]) -> str:
    rows = [YT_START]
    for title, video_id in videos:
        link = html.escape(f"https://www.youtube.com/watch?v={video_id}", quote=True)
        thumb = html.escape(f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg", quote=True)
        rows.append(
            f'<tr><td width="30%"><a href="{link}"><img width="140px" src="{thumb}" '
            f'alt="{html.escape(title, quote=True)}"></a></td>\n'
            f'<td><a href="{link}">{html.escape(title, quote=False)}</a></td></tr>'
        )
    rows.append(YT_END)
    return "\n".join(rows)


def main() -> int:
    text = README.read_text(encoding="utf-8")
    updated = text

    try:
        posts = blog_posts(fetch(BLOG_FEED))
        if posts:
            updated = replace_block(updated, BLOG_START, BLOG_END, render_blog(posts))
        else:
            print("warning: blog feed had no posts, keeping the current list", file=sys.stderr)
    except (OSError, ET.ParseError, ValueError) as err:
        print(f"warning: blog feed not read ({err}), keeping the current list", file=sys.stderr)

    try:
        videos = youtube_videos(fetch(YOUTUBE_FEED))
        if videos:
            updated = replace_block(updated, YT_START, YT_END, render_videos(videos))
        else:
            print("warning: YouTube feed had no videos, keeping the current table", file=sys.stderr)
    except (OSError, ET.ParseError, ValueError) as err:
        print(f"warning: YouTube feed not read ({err}), keeping the current table", file=sys.stderr)

    if updated == text:
        print("No feed list change")
        return 0
    README.write_text(updated, encoding="utf-8")
    print("README feed lists updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
