"""Publication-filtered XML. Origins never come from request headers."""
from datetime import timezone
from email.utils import format_datetime
from html import unescape
from html.parser import HTMLParser
import re
from xml.etree import ElementTree as ET

from sqlalchemy import select

from app.core.config import get_settings
from app.models import Post
from app.services.site_settings import config_view


def xml_text(value):
    return ''.join(c for c in str(value) if c in '\t\n\r' or 0x20 <= ord(c) <= 0xD7FF or
                   0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF)


def child(parent, name, value):
    node = ET.SubElement(parent, name)
    node.text = xml_text(value)
    return node


def post_url(identifier):
    # Matches frontend-web createWebRouter(): /posts/:id.
    return f'{get_settings().site_base_url}/posts/{identifier}'


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in ('script', 'style'):
            self.hidden += 1
        elif not self.hidden:
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if tag.lower() in ('script', 'style') and self.hidden:
            self.hidden -= 1
        elif not self.hidden:
            self.parts.append(' ')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def description(summary, content):
    source = summary.strip() if summary and summary.strip() else content
    source = re.sub(r'\[\[asset:[^\[\]\r\n]*(?:\]\]|$)', '', source, flags=re.I)[:16000]
    parser = PlainText()
    parser.feed(source)
    value = unescape(''.join(parser.parts))
    value = re.sub(r'!?\[([^\[\]\r\n]*)\]\([^()\r\n]*\)', r'\1', value)
    value = re.sub(r'^\s*(?:#{1,6}\s+|>\s*|[-*+]\s+|\d+\.\s+)', '', value, flags=re.M)
    value = re.sub(r'```[^\n]*\n?|`|\*\*|__', '', value)
    return xml_text(' '.join(value.split()))[:300] or '阅读全文'


async def sitemap(db):
    base = get_settings().site_base_url
    root = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path in ('/', '/archive', '/about'):
        child(ET.SubElement(root, 'url'), 'loc', base + path)
    rows = (await db.execute(select(Post.id, Post.updated_at).where(Post.status == 'published')
        .order_by(Post.created_at.desc(), Post.id.desc()))).all()
    for identifier, updated in rows:
        node = ET.SubElement(root, 'url')
        child(node, 'loc', post_url(identifier))
        child(node, 'lastmod', updated.astimezone(timezone.utc).isoformat())
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


async def rss(db):
    config = await config_view(db, public=True)
    root = ET.Element('rss', version='2.0')
    channel = ET.SubElement(root, 'channel')
    child(channel, 'title', config['site_title'])
    child(channel, 'link', get_settings().site_base_url + '/')
    child(channel, 'description', config['site_subtitle'])
    rows = (await db.execute(select(Post.id, Post.title, Post.summary, Post.content, Post.created_at)
        .where(Post.status == 'published').order_by(Post.created_at.desc(), Post.id.desc()).limit(50))).all()
    for identifier, title, summary, content, created in rows:
        item = ET.SubElement(channel, 'item')
        child(item, 'title', title)
        child(item, 'link', post_url(identifier))
        child(item, 'guid', post_url(identifier)).set('isPermaLink', 'true')
        child(item, 'description', description(summary, content))
        child(item, 'pubDate', format_datetime(created.astimezone(timezone.utc), usegmt=True))
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)
