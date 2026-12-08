"""
Programmatic SEO (pSEO) Static Site Generator
Generates 1,000+ SEO-optimized landing pages, JSON-LD structured data,
internal linking mesh, chunked XML sitemaps, and robots.txt.
"""

import os
import shutil
import json
import re
import hashlib
from datetime import datetime

from site_config import (
    SITE_URL, SITE_NAME, SITE_TITLE_SUFFIX, SITE_TAGLINE,
    DEFAULT_DESCRIPTION, AMAZON_AFFILIATE_TAG, PUBLISHER_NAME,
    PUBLISHER_LOGO, DEFAULT_OG_IMAGE
)
from pulp_data_engine import PulpDataEngine, slugify, strip_markdown, markdown_to_html
from enrichment_engine import get_theme_editorial_guide, get_collection_editorial_guide

CURRENT_DATE = datetime.now().strftime("%Y-%m-%d")

def escape_html(text):
    """Simple HTML escaping."""
    if not text:
        return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")

def format_seo_title(base_title, suffix=" | Softcover Books", short_suffix=" | Softcover", max_len=65):
    """Keep <title> tags concise for SERPs without truncating core title."""
    candidate = f"{base_title}{suffix}"
    if len(candidate) <= max_len:
        return candidate
    candidate_short = f"{base_title}{short_suffix}"
    if len(candidate_short) <= max_len:
        return candidate_short
    return base_title

def get_iso_language(lang_name):
    """Map human-readable book language to BCP-47/ISO 639-1 code for Schema.org inLanguage."""
    l = (lang_name or "English").strip().lower()
    mapping = {
        "afrikaans": "af",
        "english": "en",
        "french": "fr",
        "italian": "it",
        "german": "de",
        "spanish": "es",
    }
    return mapping.get(l, "en")

GENRE_AF = {
    "Desert Adventure & Foreign Legion": "Woestynavontuur & Vreemdelegioen",
    "Pirate & High Seas Swashbuckler": "Seerower & See-avontuur",
    "Masked Rogue & Highwayman": "Gemaskerde Skurk & Struikrower",
    "Hardboiled Detective & Noir Crime": "Speurder & Misdaad",
    "Jungle Adventure & Lost Worlds": "Oerwoudavontuur & Verlore Wêrelde",
    "Safari & Bushveld Adventure": "Safari & Bosveldavontuur",
    "Western & Romance Pulp Anthologies": "Wilde Weste & Kortverhale",
    "Vintage Pulp Thriller & Suspense": "Ou-Skool Riller & Spanning",
}

def localize_genre(genre_name, ui_lang="en"):
    """Return Afrikaans genre label when ui_lang == 'af', else original English."""
    if ui_lang == "af":
        return GENRE_AF.get(genre_name, genre_name)
    return genre_name

def render_sidebar(engine, active_target="home"):
    """Render consistent sidebar navigation."""
    home_link = f'<li class="nav-item-home"><a href="/" class="home-nav-link {"active" if active_target == "home" else ""}">🏠 Home</a></li>'
    reader_link = '<li class="nav-item-reader"><a href="/panther-reader.html" class="reader-nav-link">🐾 Free eBook Reader</a></li>'
    nav_links = [
        f'<li><a href="/books/" class="{"active" if active_target == "books" else ""}">📚 All Books <span class="count">({len(engine.books)})</span></a></li>',
        f'<li><a href="/series/" class="{"active" if active_target == "series" else ""}">📖 Book Series <span class="count">({len(engine.series)})</span></a></li>',
        f'<li><a href="/authors/" class="{"active" if active_target == "authors" else ""}">✍️ Authors <span class="count">({len(engine.authors)})</span></a></li>',
        f'<li><a href="/genres/" class="{"active" if active_target == "genres" else ""}">🏷️ Genres <span class="count">({len(engine.genres)})</span></a></li>',
        f'<li><a href="/themes/" class="{"active" if active_target == "themes" else ""}">🎯 Niche Themes <span class="count">({len(engine.themes)})</span></a></li>',
        f'<li><a href="/collections/" class="{"active" if active_target == "collections" else ""}">⭐ Curated Lists <span class="count">({len(engine.collections)})</span></a></li>',
    ]

    # Top genres in sidebar
    genre_links = []
    for g_slug, g in list(engine.genres.items())[:8]:
        genre_links.append(f'<li><a href="/genres/{g_slug}/" class="{"active" if active_target == f"genre-{g_slug}" else ""}">{g["name"]} <span class="count">({g["books_count"]})</span></a></li>')

    # All Series in sidebar sorted by books_count
    series_links = []
    for s_slug, s in sorted(engine.series.items(), key=lambda x: -x[1]["books_count"]):
        series_links.append(f'<li><a href="/series/{s_slug}/" class="{"active" if active_target == f"series-{s_slug}" else ""}">{escape_html(s["name"])} <span class="count">({s["books_count"]})</span></a></li>')

    return f"""
    <aside class="sidebar" id="sidebar">
      <div class="sidebar-header desktop-only">
        <a href="/" class="logo">
          Pulp Fiction <span>eBooks</span>
        </a>
      </div>
      <nav class="sidebar-nav">
        <ul class="nav-list">
          {home_link}
          {reader_link}
          <li class="nav-header" style="margin-top:0.6rem;">Explore Library</li>
          {"".join(nav_links)}
          <li class="nav-header">Popular Genres</li>
          {"".join(genre_links)}
          <li class="nav-header" style="color:var(--accent-yellow); margin-top:1.25rem;">Series</li>
          {"".join(series_links)}
        </ul>
      </nav>
    </aside>
    <script>
      (function() {{
        var sb = document.getElementById('sidebar');
        if (sb) {{
          var sp = sessionStorage.getItem('sidebar_scroll_pos');
          if (sp !== null) {{
            sb.scrollTop = parseInt(sp, 10);
          }}
        }}
      }})();
    </script>
    """

def render_mobile_header():
    """Render mobile header bar with toggle button."""
    return """
    <header class="mobile-header">
      <a href="/" class="logo">
        Pulp Fiction <span>eBooks</span>
      </a>
      <button class="mobile-menu-btn" id="mobile-menu-btn" aria-label="Toggle navigation menu">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="3" y1="6" x2="21" y2="6"/>
          <line x1="3" y1="12" x2="21" y2="12"/>
          <line x1="3" y1="18" x2="21" y2="18"/>
        </svg>
      </button>
    </header>
    """

def render_footer(engine):
    """Render comprehensive site footer with internal mesh links."""
    return f"""
    <footer class="site-footer">
      <div class="footer-grid">
        <div class="footer-col">
          <h4>Classic Pulp Fiction Ebooks</h4>
          <p>The premier library for vintage pulp fiction ebooks. Featuring French Foreign Legion sagas, pirate swashbucklers, hardboiled 1950s detectives, and untamed African adventures.</p>
        </div>
        <div class="footer-col">
          <h4>Top Genres</h4>
          <ul class="footer-links">
            <li><a href="/genres/desert-adventure-foreign-legion/">Foreign Legion &amp; Desert</a></li>
            <li><a href="/genres/pirate-high-seas-swashbuckler/">Pirate &amp; Swashbuckler</a></li>
            <li><a href="/genres/hardboiled-detective-noir-crime/">Hardboiled Noir Detective</a></li>
            <li><a href="/genres/jungle-adventure-lost-worlds/">Jungle Adventure &amp; Lost Worlds</a></li>
            <li><a href="/genres/masked-rogue-highwayman/">Masked Rogue &amp; Highwayman</a></li>
          </ul>
        </div>
        <div class="footer-col">
          <h4>Featured Authors</h4>
          <ul class="footer-links">
            <li><a href="/authors/francois-alwyn-venter/">Francois Alwyn Venter</a></li>
            <li><a href="/authors/gerrie-radlof/">Gerrie Radlof</a></li>
            <li><a href="/authors/braam-le-roux/">Braam le Roux</a></li>
            <li><a href="/authors/sandbergh-beyers/">Sandbergh Beyers</a></li>
            <li><a href="/authors/andreas-du-plessis/">Andreas du Plessis</a></li>
          </ul>
        </div>
        <div class="footer-col">
          <h4>Navigation</h4>
          <ul class="footer-links">
            <li><a href="/books/">All 300+ Books</a></li>
            <li><a href="/series/">Book Series</a></li>
            <li><a href="/authors/">All Authors</a></li>
            <li><a href="/genres/">All Genres</a></li>
            <li><a href="/themes/">Niche Themes</a></li>
            <li><a href="/collections/">Curated Collections</a></li>
            <li><a href="/sitemap.xml">XML Sitemap Index</a></li>
          </ul>
        </div>
        <div class="footer-col footer-about">
          <h4>About Us</h4>
          <p><strong>Classic Pulp Fiction Ebooks</strong> is your dedicated source for discovering and enjoying vintage South African pulp fiction, now available as digital ebooks.</p>
          <p>📧 <a href="mailto:haasbroek.pieter@gmail.com">haasbroek.pieter@gmail.com</a></p>
          <p>💬 <a href="https://wa.me/27637722878" target="_blank" rel="noopener">Chat on WhatsApp</a></p>
          <p class="footer-disclaimer">As an Amazon Associate, we earn from qualifying purchases.</p>
        </div>
      </div>
      <div class="footer-social-strip">
        <span class="footer-social-label">Follow Us:</span>
        <a href="https://www.youtube.com/@BookswithHooks" target="_blank" rel="noopener noreferrer" class="footer-social-link" title="YouTube (@BookswithHooks)" aria-label="YouTube">
          <svg fill="currentColor" viewBox="0 0 24 24"><path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>
        </a>
        <a href="https://www.facebook.com/profile.php?id=61579044552820" target="_blank" rel="noopener noreferrer" class="footer-social-link" title="Facebook" aria-label="Facebook">
          <svg fill="currentColor" viewBox="0 0 24 24"><path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/></svg>
        </a>
        <a href="https://www.instagram.com/ebookswithhooks/" target="_blank" rel="noopener noreferrer" class="footer-social-link" title="Instagram (@ebookswithhooks)" aria-label="Instagram">
          <svg fill="currentColor" viewBox="0 0 24 24"><path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z"/></svg>
        </a>
        <a href="https://www.tiktok.com/@ebookswithhooks" target="_blank" rel="noopener noreferrer" class="footer-social-link" title="TikTok (@ebookswithhooks)" aria-label="TikTok">
          <svg fill="currentColor" viewBox="0 0 24 24"><path d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.97v7.54c0 1.9-.38 3.86-1.47 5.37-1.32 1.84-3.53 2.92-5.78 2.97-2.14.05-4.33-.78-5.83-2.31-1.75-1.77-2.48-4.37-2.02-6.81.42-2.24 1.94-4.21 4.02-5.07 1.25-.53 2.66-.67 4-.41v4.14c-.75-.24-1.59-.25-2.34-.03-.84.23-1.57.84-1.92 1.62-.48 1.05-.29 2.37.49 3.23.82.91 2.12 1.28 3.3.97 1.03-.27 1.79-1.19 1.89-2.26.04-1.42.02-2.84.02-4.26V.02z"/></svg>
        </a>
        <a href="https://x.com/PieterHaasbroe2" target="_blank" rel="noopener noreferrer" class="footer-social-link" title="X (@PieterHaasbroe2)" aria-label="X">
          <svg fill="currentColor" viewBox="0 0 24 24"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>
        </a>
        <a href="https://www.threads.com/@ebookswithhooks" target="_blank" rel="noopener noreferrer" class="footer-social-link" title="Threads (@ebookswithhooks)" aria-label="Threads">
          <svg fill="currentColor" viewBox="0 0 24 24"><path d="M12.186 24C5.467 24 0 18.533 0 11.814 0 5.095 5.467-.372 12.186-.372c6.643 0 12.028 5.29 12.176 11.905H21.98C21.837 6.64 17.502 2.012 12.186 2.012 6.786 2.012 2.384 6.414 2.384 11.814c0 5.4 4.402 9.802 9.802 9.802 4.482 0 8.358-3.084 9.47-7.468H12.186v-2.384h11.758c.09.64.138 1.294.138 1.966 0 6.666-5.26 12.084-11.896 12.084v.186z"/></svg>
        </a>
        <a href="https://za.pinterest.com/BlackLeopardPulp/" target="_blank" rel="noopener noreferrer" class="footer-social-link" title="Pinterest (BlackLeopardPulp)" aria-label="Pinterest">
          <svg fill="currentColor" viewBox="0 0 24 24"><path d="M12 0C5.373 0 0 5.372 0 12c0 5.084 3.163 9.426 7.627 11.174-.105-.949-.2-2.405.042-3.441.218-.937 1.407-5.965 1.407-5.965s-.359-.719-.359-1.782c0-1.668.967-2.914 2.171-2.914 1.023 0 1.518.769 1.518 1.69 0 1.029-.655 2.568-.994 3.995-.283 1.194.599 2.169 1.777 2.169 2.133 0 3.772-2.249 3.772-5.495 0-2.873-2.064-4.882-5.012-4.882-3.414 0-5.418 2.561-5.418 5.207 0 1.031.397 2.138.893 2.738.098.119.112.224.083.345-.09.375-.291 1.199-.334 1.379-.057.241-.19.291-.439.176-1.644-.766-2.67-3.17-2.67-5.103 0-4.156 3.019-7.973 8.709-7.973 4.572 0 8.125 3.258 8.125 7.612 0 4.542-2.864 8.2-6.839 8.2-1.336 0-2.592-.695-3.022-1.514l-.823 3.138c-.298 1.144-1.103 2.578-1.642 3.449C9.284 23.834 10.609 24 12 24c6.627 0 12-5.373 12-12 0-6.628-5.373-12-12-12z"/></svg>
        </a>
      </div>
      <div class="footer-bottom">
        <p>&copy; {datetime.now().year} Classic Pulp Fiction Ebooks. All rights reserved. Built for speed, discovery, and vintage pulp preservation.</p>
      </div>
    </footer>
    """

def render_book_card(book, ui_lang="en"):
    """Render a single high-converting book card."""
    lang_badge = f'<span class="store-badge badge-{slugify(book["lang"])}">{book["lang"]}</span>'
    num_badge = f'<span class="book-number">{book["series_number"]}</span>' if book.get("series_number") and str(book["series_number"]) != "999" else ""

    if ui_lang == "af":
        by_label = "Deur"
        btn_label = book["card_btn_label"].replace("Buy on ", "Koop op ")
        details_label = "Besonderhede"
    else:
        by_label = "By"
        btn_label = book["card_btn_label"]
        details_label = "Details &amp; Synopsis"

    return f"""
    <article class="book-card" data-series="{escape_html(book['series'])}">
      <div class="book-img-wrapper">
        <a href="/books/{book['slug']}/" aria-label="{escape_html(book['title'])}">
          <img src="{book['img']}" alt="{escape_html(book['title'])} cover" loading="lazy" decoding="async" width="220" height="330">
        </a>
        {num_badge}
        {lang_badge}
      </div>
      <div class="book-content">
        <h3><a href="/books/{book['slug']}/">{escape_html(book['title'])}</a></h3>
        <p class="author">{by_label} <a href="/authors/{book['author_slug']}/">{escape_html(book['author'])}</a></p>
        <div class="book-card-actions">
          <a href="{book['amazon_url']}" target="_blank" rel="noopener noreferrer sponsored nofollow" class="btn-amazon" aria-label="{escape_html(btn_label)} - {escape_html(book['title'])}" data-title="{escape_html(book['title'])}" data-author="{escape_html(book['author'])}" data-genre="{escape_html(book['primary_genre'])}" data-amazon-url="{book['amazon_url']}">
            <svg viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 14H9V8h2v8zm4 0h-2V8h2v8z"/></svg>
            {escape_html(btn_label)}
          </a>
          <a href="/books/{book['slug']}/" class="btn-secondary">{details_label}</a>
        </div>
      </div>
    </article>
    """

def render_base_html(title, meta_desc, canonical_url, json_ld, content_html, active_target="home", og_img=DEFAULT_OG_IMAGE, engine=None, lang="en", is_404=False, og_type="website", noindex=False):
    """Base HTML wrapper with complete technical SEO meta tags, OpenGraph, Twitter, Schema.org, and scripts."""
    if not engine:
        return ""
    sidebar_html = render_sidebar(engine, active_target)
    mobile_header = render_mobile_header()
    footer_html = render_footer(engine)

    robots_directive = "noindex, follow" if (is_404 or noindex) else "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"
    og_locale = "af_ZA" if lang == "af" else "en_US"
    clean_meta_desc = strip_markdown(meta_desc)
    clean_title = strip_markdown(title)
    og_img_url = og_img if og_img.startswith('http') else SITE_URL + og_img

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape_html(clean_title)}</title>
  <meta name="description" content="{escape_html(clean_meta_desc)}" />
  <meta name="robots" content="{robots_directive}" />
  <meta name="yandex-verification" content="c6dd0cf94053564f" />
  <link rel="canonical" href="{canonical_url}" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  
  <!-- OpenGraph Meta Tags -->
  <meta property="og:site_name" content="{SITE_NAME}" />
  <meta property="og:type" content="{og_type}" />
  <meta property="og:title" content="{escape_html(clean_title)}" />
  <meta property="og:description" content="{escape_html(clean_meta_desc)}" />
  <meta property="og:url" content="{canonical_url}" />
  <meta property="og:image" content="{og_img_url}" />
  <meta property="og:image:width" content="340" />
  <meta property="og:image:height" content="510" />
  <meta property="og:image:alt" content="{escape_html(clean_title)}" />
  <meta property="og:locale" content="{og_locale}" />
  
  <!-- Twitter Cards -->
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{escape_html(clean_title)}" />
  <meta name="twitter:description" content="{escape_html(clean_meta_desc)}" />
  <meta name="twitter:image" content="{og_img_url}" />

  <!-- Preconnect and Stylesheet -->
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Cinzel:wght@600;700;900&display=swap" />
  <link rel="stylesheet" href="/style.css" />

  <!-- Schema.org JSON-LD Structured Data -->
  <script type="application/ld+json">
{json.dumps(json_ld, indent=2, ensure_ascii=False)}
  </script>

  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id=G-T4XB5JKQYT"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', 'G-T4XB5JKQYT');
  </script>
</head>
<body>
<!-- Top Announcement Banner -->
<aside class="top-announcement-bar" role="banner" aria-label="Special Free Offer">
  <a href="https://magicebooks.sendibble.com/Optin-Squeeze-Page-be2f4065-41c8629a" target="_blank" rel="noopener noreferrer" class="announcement-link">
    <div class="announcement-content">
      <span class="announcement-badge">FREE EBOOK</span>
      <span class="announcement-text"><strong>🎁 Free Download:</strong> &ldquo;Witch of the Sahara&rdquo; &ndash; Complete Vintage Pulp PDF Novel</span>
      <span class="announcement-cta">Get Instant PDF <span class="announcement-arrow">&rarr;</span></span>
    </div>
  </a>
</aside>
  {mobile_header}
  <div class="app-layout">
    {sidebar_html}
    <main class="main-content">
      {content_html}
      {footer_html}
    </main>
  </div>
  <script type="module" src="/main.js"></script>
</body>
</html>"""

class PSEOBuilder:
    def __init__(self, engine, out_dir):
        self.engine = engine
        self.out_dir = out_dir
        self.sitemap_urls = {
            "pages": [],
            "books": [],
            "series": [],
            "authors": [],
            "genres": [],
            "themes": [],
            "collections": []
        }

    def write_page(self, rel_path, html_content):
        """Write HTML content to output directory."""
        full_path = os.path.join(self.out_dir, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    def build_all(self):
        """Run complete static programmatic generation."""
        print("Starting Programmatic SEO Generation...")
        self.build_search_index()
        self.build_book_pages()
        self.build_series_pages()
        self.build_author_pages()
        self.build_genre_pages()
        self.build_theme_pages()
        self.build_collection_pages()
        self.build_directory_hubs()
        self.build_homepage()
        self.build_404_page()
        self.build_sitemaps()
        self.build_robots_txt()
        self.build_verification_files()
        self.build_redirects()
        print(f"PSEO generation finished successfully! Generated {sum(len(v) for v in self.sitemap_urls.values()) + 1} static pages.")

    def build_search_index(self):
        """Generate search-index.json for client-side live autocomplete."""
        print("Generating search-index.json...")
        index_data = {
            "books": [
                {
                    "title": b["title"],
                    "slug": b["slug"],
                    "author": b["author"],
                    "author_slug": b["author_slug"],
                    "series": b["series"],
                    "series_slug": b["series_slug"],
                    "primary_genre": b["primary_genre"],
                    "primary_genre_slug": b["primary_genre_slug"],
                    "lang": b["lang"],
                    "img": b["img"]
                }
                for b in self.engine.books
            ],
            "series": [
                {"name": s["name"], "slug": slug, "count": s["books_count"]}
                for slug, s in self.engine.series.items()
            ],
            "authors": [
                {"name": a["name"], "slug": slug, "count": a["books_count"]}
                for slug, a in self.engine.authors.items()
            ],
            "genres": [
                {"name": g["name"], "slug": slug, "count": g["books_count"]}
                for slug, g in self.engine.genres.items()
            ]
        }
        json_str = json.dumps(index_data, ensure_ascii=False)
        self.write_page("search-index.json", json_str)
        self.write_page("public/search-index.json", json_str)

    def build_book_pages(self):
        """Generate 326 Book Detail Pages (/books/[slug]/index.html)."""
        print(f"Generating {len(self.engine.books)} Book Detail Pages...")
        # Detect duplicate (title, author) pairs (e.g., Afrikaans & English editions)
        title_author_counts = {}
        for b in self.engine.books:
            key = (b["title"].strip().lower(), b["author"].strip().lower())
            title_author_counts[key] = title_author_counts.get(key, 0) + 1

        for book in self.engine.books:
            url = f"{SITE_URL}/books/{book['slug']}/"
            self.sitemap_urls["books"].append({
                "loc": url,
                "lastmod": CURRENT_DATE,
                "changefreq": "monthly",
                "priority": "0.9"
            })

            # Meta tags & duplicate-title disambiguation
            is_af_book = "afrikaans" in (book.get("lang", "")).lower()
            book_lang = "af" if is_af_book else "en"
            is_dup_edition = title_author_counts.get((book["title"].strip().lower(), book["author"].strip().lower()), 0) > 1
            edition_tag = f" ({book['lang']} Edition)" if is_dup_edition else ""
            if is_af_book:
                if book.get("store_key") == "kobo":
                    title = format_seo_title(f"{book['title']} deur {book['author']}", " | Kobo E-boek", " | Kobo")
                else:
                    title = format_seo_title(f"{book['title']} deur {book['author']}", " | Afrikaanse E-boek", " | Softcover")
                meta_desc = book.get("meta_description") or f"Lees {book['title']} deur {book['author']}. Klassieke Afrikaanse e-boek. Onmiddellike aflaai."
            else:
                if book.get("store_key") == "kobo":
                    title = format_seo_title(f"{book['title']}{edition_tag} by {book['author']}", " | Kobo Pulp Ebook", " | Kobo Ebook")
                else:
                    title = format_seo_title(f"{book['title']}{edition_tag} by {book['author']}", " | Vintage Pulp Ebook", " | Softcover")
                meta_desc = book.get("meta_description") or f"Read {book['title']} by {book['author']}. Vintage {book['primary_genre']} pulp fiction ebook. Instant digital download."
                if is_dup_edition and book["lang"].lower() not in meta_desc.lower():
                    meta_desc = f"{book['lang']} Edition: {meta_desc}"[:155]
            
            # Related books: More from author
            author_books = [b for b in self.engine.books if b['author'] == book['author'] and b['id'] != book['id']][:4]
            # Similar genre books
            genre_books = [b for b in self.engine.books if b['primary_genre'] == book['primary_genre'] and b['id'] != book['id'] and b['author'] != book['author']][:4]
            if len(genre_books) < 4:
                genre_books = [b for b in self.engine.books if b['id'] != book['id'] and b['id'] not in [ab['id'] for ab in author_books]][:4]

            home_lbl = "Tuis" if is_af_book else "Home"
            genre_disp = localize_genre(book['primary_genre'], book_lang)

            # Breadcrumbs
            breadcrumbs_html = f"""
            <nav class="breadcrumbs" aria-label="Breadcrumbs">
              <a href="/">{home_lbl}</a>
              <span class="separator">›</span>
              <a href="/genres/{book['primary_genre_slug']}/">{escape_html(genre_disp)}</a>
              <span class="separator">›</span>
              <span class="current">{escape_html(book['title'])}</span>
            </nav>
            """

            # Tag pills
            tag_pills = [f'<a href="/genres/{book["primary_genre_slug"]}/" class="tag-pill tag-pill-genre">🏷️ {escape_html(genre_disp)}</a>']
            for th in book["themes"][:4]:
                tag_pills.append(f'<a href="/themes/{slugify(th)}/" class="tag-pill">🎯 {th}</a>')

            synopsis_paras = [p.strip() for p in book['synopsis'].split("\n\n") if p.strip()]
            synopsis_html = "".join(f'<p style="margin-bottom:1rem; line-height:1.75; color:var(--text-main);">{markdown_to_html(p)}</p>' for p in synopsis_paras)

            # Story Highlights cards
            highlights_title = "⚡ Storie-hoogtepunte &amp; Sleuteltemas" if is_af_book else "⚡ Story Highlights &amp; Key Themes"
            highlights_html = ""
            if book.get("story_highlights"):
                hl_cards = []
                for hl in book["story_highlights"]:
                    hl_cards.append(f"""
                    <div style="background:var(--bg-color); border:1px solid var(--border); border-radius:10px; padding:1rem 1.25rem;">
                      <div style="display:flex; align-items:center; gap:0.5rem; margin-bottom:0.35rem;">
                        <span style="font-size:1.2rem;">{hl['icon']}</span>
                        <strong style="color:var(--accent-yellow); font-size:0.9rem;">{escape_html(hl['label'])}</strong>
                      </div>
                      <p style="font-size:0.86rem; color:var(--text-main); margin:0; line-height:1.45;">{escape_html(hl['text'])}</p>
                    </div>
                    """)
                highlights_html = f"""
                <div style="margin-top:1.75rem; margin-bottom:1.5rem;">
                  <h3 style="font-size:1.1rem; color:var(--accent-yellow); margin-bottom:0.75rem;">{highlights_title}</h3>
                  <div class="story-highlights-grid" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); gap:0.85rem;">
                    {"".join(hl_cards)}
                  </div>
                </div>
                """

            # Series Reading Order Navigation Bar
            series_nav_html = ""
            if book.get("series") and book["series"] != "Other" and (book.get("prev_book") or book.get("next_book")):
                prev_lbl = "Vorige:" if is_af_book else "Prev:"
                next_lbl = "Volgende:" if is_af_book else "Next:"
                ro_lbl = "Leesvolgorde" if is_af_book else "Reading Order"
                view_series_lbl = f"Volledige Reeks ({len(self.engine.series.get(book['series_slug'], {}).get('books', []))} Boeke)" if is_af_book else f"View Full Series ({len(self.engine.series.get(book['series_slug'], {}).get('books', []))} Books)"
                prev_link = f'<a href="/books/{book["prev_book"]["slug"]}/" class="btn-secondary" style="font-size:0.85rem; padding:0.4rem 0.8rem; text-decoration:none;">⬅️ {prev_lbl} {escape_html(book["prev_book"]["title"][:28])}</a>' if book.get("prev_book") else '<span></span>'
                next_link = f'<a href="/books/{book["next_book"]["slug"]}/" class="btn-secondary" style="font-size:0.85rem; padding:0.4rem 0.8rem; text-decoration:none;">{next_lbl} {escape_html(book["next_book"]["title"][:28])} ➡️</a>' if book.get("next_book") else '<span></span>'
                series_nav_html = f"""
                <div class="series-nav-card" style="margin:2.5rem 0 2rem; padding:1.25rem 1.5rem; background:var(--bg-surface); border:1px solid var(--border-strong); border-radius:12px;">
                  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.75rem; flex-wrap:wrap; gap:0.5rem;">
                    <span style="font-weight:700; color:var(--accent-yellow); font-size:1rem;">📖 {escape_html(book['series'])} {ro_lbl}</span>
                    <a href="/series/{book['series_slug']}/" style="font-weight:600; font-size:0.85rem; color:var(--text-muted); text-decoration:none;">{view_series_lbl} &rarr;</a>
                  </div>
                  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.75rem;">
                    {prev_link}
                    {next_link}
                  </div>
                </div>
                """

            # Archival Preservation Note
            preservation_html = ""
            if book.get("preservation_note"):
                preservation_html = f"""
                <div class="preservation-note-card" style="margin:2rem 0; padding:1.25rem 1.5rem; background:rgba(232, 160, 32, 0.05); border:1px solid var(--border); border-radius:10px;">
                  <div style="display:flex; align-items:center; gap:0.5rem; margin-bottom:0.4rem;">
                    <span>🏛️</span>
                    <strong style="color:var(--accent-yellow); font-size:0.95rem;">Vintage Pulp Preservation Project</strong>
                  </div>
                  <p style="font-size:0.88rem; color:var(--text-muted); line-height:1.6; margin:0;">
                    {markdown_to_html(book['preservation_note'])}
                  </p>
                </div>
                """

            content_html = f"""
            {breadcrumbs_html}
            
            <section class="book-detail-hero">
              <div class="book-detail-cover-wrapper">
                <img src="{book['img']}" alt="{escape_html(book['title'])} - Book Cover" width="340" height="510" fetchpriority="high" decoding="async">
              </div>
              <div class="book-detail-info">
                <div class="tags-row" style="margin-top:0;">
                  <span class="store-badge badge-{slugify(book['lang'])}" style="position:static; margin-right:0.5rem;">{"Afrikaanse Uitgawe" if is_af_book else f"{book['lang']} Edition"}</span>
                  {f'<span class="tag-pill" style="color:#fff; background:var(--accent-red); border-color:var(--accent-red);">{"Boek" if is_af_book else "Book"} #{book["series_number"]}</span>' if book.get("series_number") and str(book["series_number"]) != "999" else ""}
                </div>
                <h1>{escape_html(book['title'])}</h1>
                <div class="book-detail-meta-bar">
                  <span>{"Skrywer:" if is_af_book else "Author:"} <a href="/authors/{book['author_slug']}/" class="author-link">{escape_html(book['author'])}</a></span>
                  {f'<span>{"Reeks:" if is_af_book else "Series:"} <a href="/series/{book["series_slug"]}/" style="font-weight:700; color:var(--accent-yellow);">{escape_html(book["series"])}</a></span>' if book.get("series") and book["series"] != "Other" else ""}
                  <span>{"Formaat:" if is_af_book else "Format:"} <strong>{"Digitale E-boek" if is_af_book else book['format']}</strong></span>
                  <span>⭐ <a href="{book['amazon_url']}" target="_blank" rel="noopener noreferrer sponsored nofollow" class="reviews-link">{book['reviews_label'].replace("Reviews on ", "Resensies op ") if is_af_book else book['reviews_label']} &rarr;</a></span>
                </div>

                <div class="tags-row">
                  {"".join(tag_pills)}
                </div>

                <div class="book-synopsis">
                  <h2 style="font-size:1.3rem; margin-bottom:0.75rem; color:var(--text-main);">{"Boeksinopsis &amp; Storie-oorsig" if is_af_book else "Book Synopsis &amp; Story Overview"}</h2>
                  {synopsis_html}
                </div>

                {highlights_html}

                <div class="book-specs-grid">
                  <div class="spec-item">
                    <span class="spec-label">{"Taal" if is_af_book else "Language"}</span>
                    <span class="spec-val">{book['lang']}</span>
                  </div>
                  <div class="spec-item">
                    <span class="spec-label">{"Leestyd" if is_af_book else "Read Time"}</span>
                    <span class="spec-val">{book['read_time'].replace("hours", "uur") if is_af_book else book['read_time']}</span>
                  </div>
                  <div class="spec-item">
                    <span class="spec-label">{"Oorspronklike Era" if is_af_book else "Original Era"}</span>
                    <span class="spec-val">{"Klassieke Era (1950's–1960's)" if is_af_book else book.get('publication_era', 'Vintage Mid-Century (1950s)')}</span>
                  </div>
                  <div class="spec-item">
                    <span class="spec-label">{"Digitale Uitgawe" if is_af_book else "Digital Edition"}</span>
                    <span class="spec-val">{book.get('digital_edition_year', '2024')} {"E-boek" if is_af_book else "Ebook"}</span>
                  </div>
                  <div class="spec-item">
                    <span class="spec-label">{"Uitgewer" if is_af_book else "Publisher"}</span>
                    <span class="spec-val">Softcover Books</span>
                  </div>
                  <div class="spec-item">
                    <span class="spec-label">{"Beskikbaarheid" if is_af_book else "Availability"}</span>
                    <span class="spec-val" style="color:#00e676;">{"Onmiddellike Aflaai" if is_af_book else book['delivery']}</span>
                  </div>
                  <div class="spec-item">
                    <span class="spec-label">{"Prys" if is_af_book else "Price"}</span>
                    <span class="spec-val" style="color:var(--accent-yellow);"><a href="{book['amazon_url']}" target="_blank" rel="noopener noreferrer sponsored nofollow" style="color:var(--accent-yellow); text-decoration:none;">{f"Kyk op {book['store_name']}" if is_af_book else f"Check on {book['store_name']}"} &rarr;</a></span>
                  </div>
                </div>

                <div style="margin-top:1rem; display:flex; flex-wrap:wrap; gap:1rem; align-items:center;">
                  <a href="{book['amazon_url']}" target="_blank" rel="noopener noreferrer sponsored nofollow" class="btn-amazon btn-amazon-lg" data-title="{escape_html(book['title'])}" data-author="{escape_html(book['author'])}" data-genre="{escape_html(book['primary_genre'])}" data-amazon-url="{book['amazon_url']}">
                    <svg viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 14H9V8h2v8zm4 0h-2V8h2v8z"/></svg>
                    {book['detail_btn_label'].replace("Buy on ", "Koop op ") if is_af_book else book['detail_btn_label']}
                  </a>
                  <span style="font-size:0.85rem; color:var(--text-dim);">{f"Lees onmiddellik op e-leser, tablet, foon of rekenaar." if is_af_book else f"Read instantly on {book['devices']}."}</span>
                </div>
              </div>
            </section>

            {series_nav_html}
            {preservation_html}

            <!-- More From Author -->
            {f'''
            <section style="margin-bottom:3.5rem;">
              <div class="section-header-row">
                <h2>{"Nog Boeke deur" if is_af_book else "More Vintage Pulp by"} {escape_html(book['author'])}</h2>
                <a href="/authors/{book['author_slug']}/" style="font-weight:700; font-size:0.9rem;">{"Kyk na Alles" if is_af_book else "View All"} ({len(self.engine.authors[book['author_slug']]['books'])}) &rarr;</a>
              </div>
              <div class="product-grid">
                {"".join([render_book_card(ab, ui_lang=book_lang) for ab in author_books])}
              </div>
            </section>
            ''' if author_books else ''}

            <!-- Similar Genre Ebooks -->
            <section style="margin-bottom:3.5rem;">
              <div class="section-header-row">
                <h2>{f"Soortgelyke {escape_html(genre_disp)} E-boeke" if is_af_book else f"Similar {escape_html(book['primary_genre'])} Ebooks"}</h2>
                <a href="/genres/{book['primary_genre_slug']}/" style="font-weight:700; font-size:0.9rem;">{"Verken Genre" if is_af_book else "Explore Genre"} ({self.engine.genres[book['primary_genre_slug']]['books_count']}) &rarr;</a>
              </div>
              <div class="product-grid">
                {"".join([render_book_card(gb, ui_lang=book_lang) for gb in genre_books])}
              </div>
            </section>
            """

            # JSON-LD Structured Data
            clean_synopsis = strip_markdown(book["synopsis"])
            book_schema = {
                "@type": "Book",
                "@id": f"{url}#book",
                "mainEntityOfPage": url,
                "url": url,
                "sameAs": book["amazon_url"],
                "name": book["title"],
                "author": {
                    "@type": "Person",
                    "name": book["author"],
                    "url": f"{SITE_URL}/authors/{book['author_slug']}/"
                },
                "image": f"{SITE_URL}{book['img']}",
                "description": clean_synopsis,
                "inLanguage": get_iso_language(book["lang"]),
                "genre": book["primary_genre"],
                "keywords": ", ".join(book.get("themes", [])[:6]),
                "bookFormat": "https://schema.org/EBook",
                "copyrightYear": "1954",
                "datePublished": "1954",
                "bookEdition": f"{book.get('digital_edition_year', '2024')} Digital Ebook Edition",
                "publisher": {
                    "@type": "Organization",
                    "name": PUBLISHER_NAME,
                    "logo": {"@type": "ImageObject", "url": PUBLISHER_LOGO}
                }
            }
            if book.get("series") and book["series"] != "Other":
                book_schema["isPartOf"] = {
                    "@type": "BookSeries",
                    "name": book["series"],
                    "url": f"{SITE_URL}/series/{book['series_slug']}/"
                }

            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    book_schema,
                    {
                        "@type": "BreadcrumbList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_URL}/"},
                            {"@type": "ListItem", "position": 2, "name": book["primary_genre"], "item": f"{SITE_URL}/genres/{book['primary_genre_slug']}/"},
                            {"@type": "ListItem", "position": 3, "name": book["title"], "item": url}
                        ]
                    }
                ]
            }

            html = render_base_html(
                title=title,
                meta_desc=meta_desc,
                canonical_url=url,
                json_ld=json_ld,
                content_html=content_html,
                active_target="books",
                og_img=book["img"],
                engine=self.engine,
                lang=book_lang
            )
            self.write_page(f"books/{book['slug']}/index.html", html)

    def build_series_pages(self):
        """Generate Series Pages (/series/[slug]/index.html)."""
        print(f"Generating {len(self.engine.series)} Series Pages...")
        for slug, series in self.engine.series.items():
            url = f"{SITE_URL}/series/{slug}/"
            self.sitemap_urls["series"].append({
                "loc": url,
                "lastmod": CURRENT_DATE,
                "changefreq": "weekly",
                "priority": "0.85"
            })

            series_lang = "af" if any("afrikaans" in l.lower() for l in series["languages"]) and not any("english" in l.lower() for l in series["languages"]) else "en"
            is_af_series = (series_lang == "af")
            if is_af_series:
                title = format_seo_title(f"{series['name']} - Reeks Leesvolgorde")
                meta_desc = f"Ontdek al {series['books_count']} boeke in {series['name']}. Lees storiesinopsisse, bekyk voorblaaie en koop digitale uitgawes in leesvolgorde."
                home_lbl, series_lbl = "Tuis", "Reekse"
                badge_lbl = "📖 Volledige Boekreeks"
                tagline_lbl = f"{series['books_count']} Opwindende Boeke in Chronologiese Leesvolgorde"
                langs_lbl = "Tale:"
                grid_heading = f"Al {series['books_count']} Boeke in {escape_html(series['name'])} (Leesvolgorde)"
            else:
                title = format_seo_title(f"{series['name']} - Series Reading Order")
                meta_desc = f"Discover all {series['books_count']} books in {series['name']}. Read story synopses, browse cover art, and buy digital editions in chronological order."
                home_lbl, series_lbl = "Home", "Series"
                badge_lbl = "📖 Complete Book Series"
                tagline_lbl = f"{series['books_count']} Thrilling Books in Chronological Reading Order"
                langs_lbl = "Languages:"
                grid_heading = f"All {series['books_count']} Books in {escape_html(series['name'])} (Reading Order)"

            breadcrumbs_html = f"""
            <nav class="breadcrumbs" aria-label="Breadcrumbs">
              <a href="/">{home_lbl}</a>
              <span class="separator">›</span>
              <a href="/series/">{series_lbl}</a>
              <span class="separator">›</span>
              <span class="current">{escape_html(series['name'])}</span>
            </nav>
            """

            genre_pills = [f'<a href="/genres/{slugify(g)}/" class="tag-pill tag-pill-genre">🏷️ {escape_html(localize_genre(g, series_lang))}</a>' for g in series["genres"]]
            lang_pills = [f'<span class="store-badge badge-{slugify(l)}" style="position:static; margin-right:0.4rem;">{l}</span>' for l in series["languages"]]

            content_html = f"""
            {breadcrumbs_html}
            
            <section class="hub-hero">
              <div class="hero-badge">{badge_lbl}</div>
              <h1>{escape_html(series['name'])}</h1>
              <p class="hub-tagline">{tagline_lbl}</p>
              <div class="tags-row" style="margin-bottom:1rem;">
                <span style="font-size:0.9rem; color:var(--text-dim); margin-right:0.5rem;">{langs_lbl}</span>
                {"".join(lang_pills)}
              </div>
              <div class="tags-row" style="margin-bottom:1.5rem;">
                {"".join(genre_pills)}
              </div>
              <p class="hub-description">{markdown_to_html(escape_html(series['description']))}</p>
            </section>

            <section style="margin-bottom:3rem;">
              <div class="section-header-row">
                <h2>{grid_heading}</h2>
              </div>
              <div class="product-grid">
                {"".join([render_book_card(b, ui_lang=series_lang) for b in series['books']])}
              </div>
            </section>
            """

            clean_series_desc = strip_markdown(series["description"])
            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "CollectionPage",
                        "@id": url,
                        "name": f"{series['name']} - Book Series",
                        "description": clean_series_desc
                    },
                    {
                        "@type": "ItemList",
                        "name": f"Books in {series['name']}",
                        "itemListElement": [
                            {
                                "@type": "ListItem",
                                "position": idx + 1,
                                "name": b["title"],
                                "url": f"{SITE_URL}/books/{b['slug']}/"
                            }
                            for idx, b in enumerate(series["books"])
                        ]
                    },
                    {
                        "@type": "BreadcrumbList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_URL}/"},
                            {"@type": "ListItem", "position": 2, "name": "Series", "item": f"{SITE_URL}/series/"},
                            {"@type": "ListItem", "position": 3, "name": series["name"], "item": url}
                        ]
                    }
                ]
            }

            html = render_base_html(
                title=title,
                meta_desc=meta_desc,
                canonical_url=url,
                json_ld=json_ld,
                content_html=content_html,
                active_target=f"series-{slug}",
                og_img=series["sample_covers"][0] if series["sample_covers"] else DEFAULT_OG_IMAGE,
                engine=self.engine,
                lang=series_lang,
                noindex=False
            )
            self.write_page(f"series/{slug}/index.html", html)

    def build_author_pages(self):
        """Generate Author Hub Pages (/authors/[slug]/index.html)."""
        print(f"Generating {len(self.engine.authors)} Author Hub Pages...")
        # Clean up obsolete author directories
        author_dir = os.path.join(self.out_dir, "authors")
        if os.path.exists(author_dir):
            valid_slugs = set(self.engine.authors.keys())
            for item in os.listdir(author_dir):
                item_path = os.path.join(author_dir, item)
                if os.path.isdir(item_path) and item not in valid_slugs:
                    shutil.rmtree(item_path, ignore_errors=True)

        for slug, author in self.engine.authors.items():
            url = f"{SITE_URL}/authors/{slug}/"
            self.sitemap_urls["authors"].append({
                "loc": url,
                "lastmod": CURRENT_DATE,
                "changefreq": "weekly",
                "priority": "0.8"
            })

            title = f"{author['name']} - Vintage Pulp Fiction Bibliography | Softcover Books"
            meta_desc = f"Explore classic vintage pulp fiction ebooks by {author['name']}. Browse {author['books_count']} legendary paperback novels in digital editions."

            breadcrumbs_html = f"""
            <nav class="breadcrumbs" aria-label="Breadcrumbs">
              <a href="/">Home</a>
              <span class="separator">›</span>
              <a href="/authors/">Authors</a>
              <span class="separator">›</span>
              <span class="current">{escape_html(author['name'])}</span>
            </nav>
            """

            genre_pills = [f'<a href="/genres/{slugify(g)}/" class="tag-pill tag-pill-genre">🏷️ {g}</a>' for g in author["primary_genres"]]

            content_html = f"""
            {breadcrumbs_html}
            
            <section class="hub-hero">
              <div class="hero-badge">✍️ Author Spotlight</div>
              <h1>{escape_html(author['name'])}</h1>
              <p class="hub-tagline">{author['books_count']} Classic Pulp Fiction Ebooks in Complete Bibliography</p>
              <div class="tags-row" style="margin-bottom:1.5rem;">
                {"".join(genre_pills)}
              </div>
              <p class="hub-description">{escape_html(author['bio'])}</p>
            </section>

            <section style="margin-bottom:3rem;">
              <div class="section-header-row">
                <h2>Complete Bibliography by {escape_html(author['name'])} ({author['books_count']} Titles)</h2>
              </div>
              <div class="product-grid">
                {"".join([render_book_card(b) for b in author['books']])}
              </div>
            </section>
            """

            clean_bio = strip_markdown(author["bio"])
            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "ProfilePage",
                        "@id": url,
                        "name": f"{author['name']} - Author Bibliography",
                        "mainEntity": {
                            "@type": "Person",
                            "name": author["name"],
                            "description": clean_bio
                        }
                    },
                    {
                        "@type": "ItemList",
                        "name": f"Pulp Fiction Ebooks by {author['name']}",
                        "itemListElement": [
                            {
                                "@type": "ListItem",
                                "position": idx + 1,
                                "name": b["title"],
                                "url": f"{SITE_URL}/books/{b['slug']}/"
                            }
                            for idx, b in enumerate(author["books"])
                        ]
                    },
                    {
                        "@type": "BreadcrumbList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_URL}/"},
                            {"@type": "ListItem", "position": 2, "name": "Authors", "item": f"{SITE_URL}/authors/"},
                            {"@type": "ListItem", "position": 3, "name": author["name"], "item": url}
                        ]
                    }
                ]
            }

            html = render_base_html(
                title=title,
                meta_desc=meta_desc,
                canonical_url=url,
                json_ld=json_ld,
                content_html=content_html,
                active_target="authors",
                og_img=author["sample_covers"][0] if author["sample_covers"] else DEFAULT_OG_IMAGE,
                engine=self.engine,
                noindex=False
            )
            self.write_page(f"authors/{slug}/index.html", html)

    def build_genre_pages(self):
        """Generate Genre Hub & Subgenre Pages (/genres/[slug]/index.html)."""
        print(f"Generating {len(self.engine.genres)} Genre Hub Pages...")
        # Clean up obsolete genre directories
        genres_dir = os.path.join(self.out_dir, "genres")
        if os.path.exists(genres_dir):
            valid_slugs = set(self.engine.genres.keys())
            for item in os.listdir(genres_dir):
                item_path = os.path.join(genres_dir, item)
                if os.path.isdir(item_path) and item not in valid_slugs:
                    shutil.rmtree(item_path, ignore_errors=True)

        for slug, genre in self.engine.genres.items():
            url = f"{SITE_URL}/genres/{slug}/"
            self.sitemap_urls["genres"].append({
                "loc": url,
                "lastmod": CURRENT_DATE,
                "changefreq": "weekly",
                "priority": "0.85"
            })

            title = f"{genre['title']} | Softcover Books"
            meta_desc = f"Discover {genre['books_count']}+ classic {genre['name']} vintage pulp fiction novels available online. {genre['tagline']}."

            breadcrumbs_html = f"""
            <nav class="breadcrumbs" aria-label="Breadcrumbs">
              <a href="/">Home</a>
              <span class="separator">›</span>
              <a href="/genres/">Genres</a>
              <span class="separator">›</span>
              <span class="current">{escape_html(genre['name'])}</span>
            </nav>
            """

            trope_pills = [f'<span class="tag-pill">🔥 {t}</span>' for t in genre.get("tropes", [])]
            subgenre_pills = [f'<a href="/genres/{slugify(sg)}/" class="tag-pill tag-pill-genre">🏷️ {sg}</a>' for sg in genre.get("subgenres", [])]

            content_html = f"""
            {breadcrumbs_html}
            
            <section class="hub-hero">
              <div class="hero-badge">🏷️ Pulp Fiction Genre Guide</div>
              <h1>{escape_html(genre['title'])}</h1>
              <p class="hub-tagline">{escape_html(genre['tagline'])}</p>
              
              {f'<div class="tags-row" style="margin-bottom:1.5rem;"><strong>Key Tropes:</strong> {"".join(trope_pills)}</div>' if trope_pills else ''}

              <p class="hub-description">{escape_html(genre['guide'])}</p>
            </section>

            <section style="margin-bottom:3rem;">
              <div class="section-header-row">
                <h2>Explore All {genre['books_count']} {escape_html(genre['name'])} Ebooks</h2>
              </div>
              <div class="product-grid">
                {"".join([render_book_card(b) for b in genre['books']])}
              </div>
            </section>
            """

            clean_guide = strip_markdown(genre["guide"])
            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "CollectionPage",
                        "@id": url,
                        "name": genre["title"],
                        "description": clean_guide
                    },
                    {
                        "@type": "ItemList",
                        "name": f"Pulp Fiction Ebooks in {genre['name']}",
                        "itemListElement": [
                            {
                                "@type": "ListItem",
                                "position": idx + 1,
                                "name": b["title"],
                                "url": f"{SITE_URL}/books/{b['slug']}/"
                            }
                            for idx, b in enumerate(genre["books"])
                        ]
                    },
                    {
                        "@type": "BreadcrumbList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_URL}/"},
                            {"@type": "ListItem", "position": 2, "name": "Genres", "item": f"{SITE_URL}/genres/"},
                            {"@type": "ListItem", "position": 3, "name": genre["name"], "item": url}
                        ]
                    }
                ]
            }

            html = render_base_html(
                title=title,
                meta_desc=meta_desc,
                canonical_url=url,
                json_ld=json_ld,
                content_html=content_html,
                active_target=f"genre-{slug}",
                og_img=genre["books"][0]["img"] if genre["books"] else DEFAULT_OG_IMAGE,
                engine=self.engine,
                noindex=False
            )
            self.write_page(f"genres/{slug}/index.html", html)

    def build_theme_pages(self):
        """Generate Niche Theme/Tag Landing Pages (/themes/[slug]/index.html)."""
        print(f"Generating {len(self.engine.themes)} Niche Theme Pages...")
        # Clean up obsolete theme directories
        themes_dir = os.path.join(self.out_dir, "themes")
        if os.path.exists(themes_dir):
            valid_slugs = set(self.engine.themes.keys())
            for item in os.listdir(themes_dir):
                item_path = os.path.join(themes_dir, item)
                if os.path.isdir(item_path) and item not in valid_slugs:
                    shutil.rmtree(item_path, ignore_errors=True)

        for slug, theme in self.engine.themes.items():
            url = f"{SITE_URL}/themes/{slug}/"
            is_thin_theme = theme["books_count"] <= 2
            if not is_thin_theme:
                self.sitemap_urls["themes"].append({
                    "loc": url,
                    "lastmod": CURRENT_DATE,
                    "changefreq": "monthly",
                    "priority": "0.75"
                })

            title = format_seo_title(theme['title'])
            meta_desc = f"Browse vintage {theme['name']} pulp fiction ebooks. Discover {theme['books_count']} exciting retro paperback novels."

            breadcrumbs_html = f"""
            <nav class="breadcrumbs" aria-label="Breadcrumbs">
              <a href="/">Home</a>
              <span class="separator">›</span>
              <a href="/themes/">Themes</a>
              <span class="separator">›</span>
              <span class="current">{escape_html(theme['name'])}</span>
            </nav>
            """

            # Related themes
            all_other_themes = [t for t_slug, t in self.engine.themes.items() if t_slug != slug]
            h = sum(ord(c) for c in slug) % (len(all_other_themes) - 6 if len(all_other_themes) > 6 else 1)
            related_themes = list(all_other_themes[h:h+6])

            # Strengthen internal linking for niche themes like dime-novel-heroes
            theme_cross_map = {
                "fast-paced-action": "dime-novel-heroes",
                "dime-novel-thrills": "dime-novel-heroes",
                "vintage-paperbacks": "dime-novel-heroes",
                "bounty-hunters": "dime-novel-heroes",
                "wild-west-outlaws": "dime-novel-heroes",
                "undercover-cops": "underground-informants",
                "wandering-detectives": "underground-informants",
            }
            if slug in theme_cross_map:
                target_th_slug = theme_cross_map[slug]
                target_th = self.engine.themes.get(target_th_slug)
                if target_th and target_th not in related_themes:
                    related_themes = [target_th] + related_themes[:5]
            elif slug == "dime-novel-heroes":
                preferred_slugs = ["dime-novel-thrills", "fast-paced-action", "vintage-paperbacks", "bounty-hunters", "wild-west-outlaws"]
                preferred_ths = [self.engine.themes[ps] for ps in preferred_slugs if ps in self.engine.themes]
                if preferred_ths:
                    related_themes = preferred_ths[:6]

            related_themes_html = "".join([f'<a href="/themes/{t["slug"]}/" class="tag-pill" style="padding:0.4rem 0.8rem; font-size:0.85rem;">🎯 {t["name"]} ({t["books_count"]})</a>' for t in related_themes])

            theme_guide_text = get_theme_editorial_guide(theme['name'], theme['books_count'])

            content_html = f"""
            {breadcrumbs_html}
            
            <section class="hub-hero">
              <div class="hero-badge">🎯 Niche Pulp Theme</div>
              <h1>{escape_html(theme['name'])} Pulp Fiction Ebooks</h1>
              <p class="hub-tagline">{escape_html(theme['tagline'])}</p>
              <p class="hub-description">{markdown_to_html(escape_html(theme_guide_text))}</p>
            </section>

            <section style="margin-bottom:3rem;">
              <div class="section-header-row">
                <h2>Featured {escape_html(theme['name'])} Titles ({theme['books_count']})</h2>
              </div>
              <div class="product-grid">
                {"".join([render_book_card(b) for b in theme['books']])}
              </div>
            </section>

            <section style="margin-top:2.5rem; margin-bottom:3rem; border-top:1px solid var(--border); padding-top:1.5rem;">
              <h3 style="font-size:1.2rem; margin-bottom:1rem; color:var(--text-main);">Explore Related Pulp Themes</h3>
              <div class="tags-row" style="margin-top:0.5rem;">
                {related_themes_html}
              </div>
            </section>
            """

            clean_theme_guide = strip_markdown(theme_guide_text)
            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "CollectionPage",
                        "@id": url,
                        "name": theme["title"],
                        "description": clean_theme_guide
                    },
                    {
                        "@type": "ItemList",
                        "name": f"Pulp Fiction Novels featuring {theme['name']}",
                        "itemListElement": [
                            {
                                "@type": "ListItem",
                                "position": idx + 1,
                                "name": b["title"],
                                "url": f"{SITE_URL}/books/{b['slug']}/"
                            }
                            for idx, b in enumerate(theme["books"])
                        ]
                    },
                    {
                        "@type": "BreadcrumbList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_URL}/"},
                            {"@type": "ListItem", "position": 2, "name": "Themes", "item": f"{SITE_URL}/themes/"},
                            {"@type": "ListItem", "position": 3, "name": theme["name"], "item": url}
                        ]
                    }
                ]
            }

            html = render_base_html(
                title=title,
                meta_desc=meta_desc,
                canonical_url=url,
                json_ld=json_ld,
                content_html=content_html,
                active_target="themes",
                og_img=theme["books"][0]["img"] if theme["books"] else DEFAULT_OG_IMAGE,
                engine=self.engine,
                noindex=is_thin_theme
            )
            self.write_page(f"themes/{slug}/index.html", html)

    def build_collection_pages(self):
        """Generate 550+ Curated Collection Landing Pages (/collections/[slug]/index.html)."""
        print(f"Generating {len(self.engine.collections)} Curated Collection Pages...")
        # Clean up obsolete collection directories
        col_dir = os.path.join(self.out_dir, "collections")
        if os.path.exists(col_dir):
            valid_slugs = set(col["slug"] for col in self.engine.collections)
            for item in os.listdir(col_dir):
                item_path = os.path.join(col_dir, item)
                if os.path.isdir(item_path) and item not in valid_slugs:
                    shutil.rmtree(item_path, ignore_errors=True)

        for col in self.engine.collections:
            url = f"{SITE_URL}/collections/{col['slug']}/"
            is_primary = col.get("is_primary", True)
            primary_slug = col.get("primary_slug", col["slug"])
            canonical_url = url if is_primary else f"{SITE_URL}/collections/{primary_slug}/"
            if is_primary:
                self.sitemap_urls["collections"].append({
                    "loc": url,
                    "lastmod": CURRENT_DATE,
                    "changefreq": "monthly",
                    "priority": "0.8"
                })

            title = format_seo_title(f"{col['title']} - Pulp Ebooks", " | Softcover Books", " | Softcover")
            meta_desc = f"{col['description']} Read top-rated vintage pulp fiction books in digital editions today."

            breadcrumbs_html = f"""
            <nav class="breadcrumbs" aria-label="Breadcrumbs">
              <a href="/">Home</a>
              <span class="separator">\u203a</span>
              <a href="/collections/">Collections</a>
              <span class="separator">\u203a</span>
              <span class="current">{escape_html(col['title'])}</span>
            </nav>
            """

            # Related collections (same category or nearby)
            same_cat = [c for c in self.engine.collections if c['slug'] != col['slug'] and c.get('category') == col.get('category')]
            if len(same_cat) >= 4:
                related_cols = list(same_cat[:4])
            else:
                h = sum(ord(c) for c in col['slug']) % (len(self.engine.collections) - 5)
                related_cols = [c for c in self.engine.collections[h:h+6] if c['slug'] != col['slug']][:4]

            # Cross-linking mesh for orphaned and isolated collections
            collection_cross_map = {
                "fast-paced-action-ebooks-for-weekend-reading": "best-radio-drama-style-cliffhangers-ebooks-on-amazon",
                "best-fast-paced-pulp-mysteries-ebooks-on-amazon": "best-radio-drama-style-cliffhangers-ebooks-on-amazon",
                "best-mens-adventure-vintage-paperbacks-ebooks-on-amazon": "best-golden-age-paperback-thrillers-ebooks-on-amazon",
                "best-vintage-crime-paperbacks-ebooks-on-amazon": "best-golden-age-paperback-thrillers-ebooks-on-amazon",
                "best-high-seas-pirate-action-ebooks-on-amazon": "best-vintage-maritime-ghost-ship-tales-ebooks-on-amazon",
                "classic-maritime-adventure-novels-on-amazon": "best-vintage-maritime-ghost-ship-tales-ebooks-on-amazon",
                "best-sahara-military-survival-ebooks-on-amazon": "complete-sahara-adventure-reading-order",
                "must-read-desert-survival-thrillers": "complete-sahara-adventure-reading-order",
                "best-francois-alwyn-venter-adventure-ebooks-on-amazon": "complete-sahara-adventure-reading-order",
                "best-oloff-the-pirate-high-seas-ebooks-on-amazon": "complete-oloff-the-pirate-series-reading-order",
                "ultimate-pirate-pulp-adventure-ebooks": "complete-oloff-the-pirate-series-reading-order",
            }
            if col['slug'] in collection_cross_map:
                target_col_slug = collection_cross_map[col['slug']]
                target_col = next((c for c in self.engine.collections if c['slug'] == target_col_slug), None)
                if target_col and target_col not in related_cols:
                    related_cols = [target_col] + [c for c in related_cols if c['slug'] != target_col_slug][:3]
            elif col['slug'] == "best-radio-drama-style-cliffhangers-ebooks-on-amazon":
                preferred = ["fast-paced-action-ebooks-for-weekend-reading", "best-fast-paced-pulp-mysteries-ebooks-on-amazon", "pulp-thrillers-for-fans-of-conan-and-tarzan", "best-revolver-shootout-action-ebooks-on-amazon"]
                related_cols = [c for c in self.engine.collections if c['slug'] in preferred][:4]
            elif col['slug'] == "best-golden-age-paperback-thrillers-ebooks-on-amazon":
                preferred = ["best-mens-adventure-vintage-paperbacks-ebooks-on-amazon", "best-vintage-crime-paperbacks-ebooks-on-amazon", "underground-noir-crime-paperbacks", "best-pulp-fiction-masterpieces-ebooks-on-amazon"]
                related_cols = [c for c in self.engine.collections if c['slug'] in preferred][:4]
            elif col['slug'] == "best-vintage-maritime-ghost-ship-tales-ebooks-on-amazon":
                preferred = ["classic-maritime-adventure-novels-on-amazon", "best-high-seas-pirate-action-ebooks-on-amazon", "ultimate-pirate-pulp-adventure-ebooks", "best-swashbuckling-buccaneer-ebooks-on-amazon"]
                related_cols = [c for c in self.engine.collections if c['slug'] in preferred][:4]
            elif col['slug'] == "complete-sahara-adventure-reading-order":
                preferred = ["must-read-desert-survival-thrillers", "best-sahara-military-survival-ebooks-on-amazon", "top-10-classic-foreign-legion-novels", "best-french-foreign-legion-ebooks-on-amazon"]
                related_cols = [c for c in self.engine.collections if c['slug'] in preferred][:4]

            related_cols_html = "".join([
                f'<a href="/collections/{rc["slug"]}/" style="display:block; padding:1rem; background:var(--bg-surface); border:1px solid var(--border); border-radius:8px; text-decoration:none; color:inherit; transition:border-color 0.2s, transform 0.2s;">' +
                f'<strong style="color:var(--accent-yellow); display:block; margin-bottom:0.25rem; font-size:0.95rem;">&#11088; {escape_html(rc["title"])}</strong>' +
                f'<span style="font-size:0.8rem; color:var(--text-dim); line-height:1.4; display:block;">{escape_html(rc["description"][:110])}...</span>' +
                f'</a>'
                for rc in related_cols
            ])

            # --- Unique editorial intro section ---
            col_category = col.get("category", "pulp fiction")
            first_books = col["books"][:3]
            featured_titles = ", ".join(f'"{escape_html(b["title"])}" ' for b in first_books).strip() if first_books else ""
            featured_authors_set = list({b.get("author", "") for b in col["books"] if b.get("author")})[:3]
            editorial_para1, editorial_para2, editorial_para3 = get_collection_editorial_guide(
                col["title"],
                col_category,
                col["books_count"],
                col["books"]
            )

            editorial_html = f"""
            <article style="margin:2rem 0 2.5rem; background:var(--bg-surface); border:1px solid var(--border); border-radius:10px; padding:1.5rem 2rem;">
              <h2 style="font-size:1.25rem; color:var(--accent-yellow); margin-bottom:1rem;">&#128214; Why Read This Collection?</h2>
              <p style="line-height:1.75; margin-bottom:0.9rem; color:var(--text-main);">{markdown_to_html(escape_html(editorial_para1))}</p>
              <p style="line-height:1.75; margin-bottom:0.9rem; color:var(--text-main);">{markdown_to_html(escape_html(editorial_para2))}</p>
              <p style="line-height:1.75; color:var(--text-main);">{markdown_to_html(escape_html(editorial_para3))}</p>
            </article>
            """

            # --- FAQ section ---
            faq_q1 = f"What makes this {escape_html(col['title'])} collection special?"
            faq_a1 = (
                f"{escape_html(col['description'])} We have curated exactly {col['books_count']} titles "
                f"that best capture the theme, ensuring every recommendation is worth your reading time."
            )
            faq_q2 = "Are these ebooks available on Amazon Kindle?"
            faq_a2 = (
                "Yes \u2014 every title in this collection is available as a Kindle ebook on Amazon. "
                "Simply click any book card to visit its Amazon product page. "
                "Most titles are priced affordably, often under $5, and many are included in Kindle Unlimited subscriptions."
            )
            faq_q3 = "How do I choose which book to read first?"
            faq_a3 = (
                "We recommend starting with the book listed first \u2014 our ranking places the most acclaimed and representative "
                "titles at the top. However, every book in this list is worth reading. "
                "If you are new to the genre, choose a title whose cover or synopsis grabs you most immediately \u2014 "
                "pulp fiction rewards instinctive picks."
            )

            faq_html = f"""
            <section style="margin:2.5rem 0 3rem;" aria-label="Frequently Asked Questions">
              <h2 style="font-size:1.2rem; margin-bottom:1.25rem; color:var(--text-main);">&#10067; Frequently Asked Questions</h2>
              <div style="border:1px solid var(--border); border-radius:8px; overflow:hidden;">
                <details style="padding:1rem 1.25rem; border-bottom:1px solid var(--border);">
                  <summary style="font-weight:600; cursor:pointer; color:var(--text-main); font-size:0.97rem;">{faq_q1}</summary>
                  <p style="margin-top:0.75rem; line-height:1.7; color:var(--text-dim); font-size:0.93rem;">{faq_a1}</p>
                </details>
                <details style="padding:1rem 1.25rem; border-bottom:1px solid var(--border);">
                  <summary style="font-weight:600; cursor:pointer; color:var(--text-main); font-size:0.97rem;">{faq_q2}</summary>
                  <p style="margin-top:0.75rem; line-height:1.7; color:var(--text-dim); font-size:0.93rem;">{faq_a2}</p>
                </details>
                <details style="padding:1rem 1.25rem;">
                  <summary style="font-weight:600; cursor:pointer; color:var(--text-main); font-size:0.97rem;">{faq_q3}</summary>
                  <p style="margin-top:0.75rem; line-height:1.7; color:var(--text-dim); font-size:0.93rem;">{faq_a3}</p>
                </details>
              </div>
            </section>
            """

            content_html = f"""
            {breadcrumbs_html}

            <section class="hub-hero">
              <div class="hero-badge">&#11088; Curated Reading List</div>
              <h1>{escape_html(col['title'])}</h1>
              <p class="hub-tagline">Handpicked selection of {col['books_count']} thrilling pulp fiction ebooks</p>
              <p class="hub-description">{escape_html(col['description'])} Discover high-velocity plots, unforgettable vintage characters, and instant digital reading.</p>
            </section>

            {editorial_html}

            <section style="margin-bottom:3rem;">
              <div class="section-header-row">
                <h2>Ranked Book Recommendations ({col['books_count']} Ebooks)</h2>
              </div>
              <div class="product-grid">
                {"".join([render_book_card(b) for b in col['books']])}
              </div>
            </section>

            {faq_html}

            <section style="margin-top:2.5rem; margin-bottom:3rem; border-top:1px solid var(--border); padding-top:1.5rem;">
              <h3 style="font-size:1.2rem; margin-bottom:1rem; color:var(--text-main);">Related Curated Lists &amp; Reading Guides</h3>
              <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:1rem;">
                {related_cols_html}
              </div>
            </section>
            """

            clean_col_desc = strip_markdown(col["description"])
            faq_q1_clean = strip_markdown(faq_q1)
            faq_a1_clean = strip_markdown(faq_a1)
            faq_q2_clean = strip_markdown(faq_q2)
            faq_a2_clean = strip_markdown(faq_a2)
            faq_q3_clean = strip_markdown(faq_q3)
            faq_a3_clean = strip_markdown(faq_a3)
            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    {
                        "@type": "Article",
                        "@id": url,
                        "headline": col["title"],
                        "description": clean_col_desc,
                        "datePublished": "2024-01-01",
                        "dateModified": CURRENT_DATE,
                        "author": {
                            "@type": "Organization",
                            "name": PUBLISHER_NAME,
                            "url": SITE_URL
                        },
                        "publisher": {
                            "@type": "Organization",
                            "name": PUBLISHER_NAME,
                            "logo": {
                                "@type": "ImageObject",
                                "url": PUBLISHER_LOGO
                            }
                        },
                        "mainEntityOfPage": {
                            "@type": "WebPage",
                            "@id": url
                        }
                    },
                    {
                        "@type": "ItemList",
                        "name": col["title"],
                        "itemListElement": [
                            {
                                "@type": "ListItem",
                                "position": idx + 1,
                                "name": b["title"],
                                "url": f"{SITE_URL}/books/{b['slug']}/"
                            }
                            for idx, b in enumerate(col["books"])
                        ]
                    },
                    {
                        "@type": "FAQPage",
                        "mainEntity": [
                            {
                                "@type": "Question",
                                "name": faq_q1_clean,
                                "acceptedAnswer": {"@type": "Answer", "text": faq_a1_clean}
                            },
                            {
                                "@type": "Question",
                                "name": faq_q2_clean,
                                "acceptedAnswer": {"@type": "Answer", "text": faq_a2_clean}
                            },
                            {
                                "@type": "Question",
                                "name": faq_q3_clean,
                                "acceptedAnswer": {"@type": "Answer", "text": faq_a3_clean}
                            }
                        ]
                    },
                    {
                        "@type": "BreadcrumbList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_URL}/"},
                            {"@type": "ListItem", "position": 2, "name": "Collections", "item": f"{SITE_URL}/collections/"},
                            {"@type": "ListItem", "position": 3, "name": col["title"], "item": url}
                        ]
                    }
                ]
            }

            html = render_base_html(
                title=title,
                meta_desc=meta_desc,
                canonical_url=canonical_url,
                json_ld=json_ld,
                content_html=content_html,
                active_target="collections",
                og_img=col["books"][0]["img"] if col["books"] else DEFAULT_OG_IMAGE,
                og_type="article",
                engine=self.engine,
                noindex=False
            )
            self.write_page(f"collections/{col['slug']}/index.html", html)

    def build_directory_hubs(self):
        """Generate Directory Hub Index Pages: /books/, /authors/, /genres/, /themes/, /collections/, /series/."""
        print("Generating Directory Hub Index Pages...")

        # 1. /books/index.html
        books_url = f"{SITE_URL}/books/"
        self.sitemap_urls["pages"].append({"loc": books_url, "lastmod": CURRENT_DATE, "changefreq": "daily", "priority": "1.0"})
        books_content = f"""
        <section class="hero">
          <div class="hero-badge">📚 Complete Library Catalog</div>
          <h1>All {len(self.engine.books)} Vintage Pulp Fiction Ebooks</h1>
          <p>Search, filter, and discover classic French Foreign Legion adventures, swashbuckling pirates, hardboiled crime sleuths, and lost jungle worlds.</p>
        </section>

        <form action="/books/" method="get" class="pseo-search-container" role="search" onsubmit="return false;">
          <svg class="pseo-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          <input type="search" name="q" id="pseo-search" class="pseo-search-input" placeholder="Search by title, author, or series keyword..." autocomplete="off">
          <div id="search-results-count" style="margin-top:0.5rem; font-size:0.85rem; color:var(--accent-yellow);"></div>
        </form>

        <div id="no-results-msg" class="no-results-card" style="display:none;">
          <h3>No matching books found</h3>
          <p>We couldn't find any books matching your search. Try searching for an author, series, or keyword.</p>
          <button type="button" class="btn btn-primary" id="clear-search-btn" style="margin-top:1rem; cursor:pointer;">Show All Books</button>
        </div>

        <div class="product-grid">
          {"".join([render_book_card(b) for b in self.engine.books])}
        </div>
        """
        books_json_ld = {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"All {len(self.engine.books)} Vintage Pulp Fiction Ebooks",
            "url": books_url,
            "description": "Complete library catalog of vintage pulp fiction ebooks available in digital editions."
        }
        self.write_page("books/index.html", render_base_html(
            title=f"All {len(self.engine.books)} Vintage Pulp Fiction Ebooks | Softcover Books",
            meta_desc=f"Browse our complete catalog of {len(self.engine.books)} vintage pulp fiction ebooks. Search desert adventures, pirate sagas, noir mysteries, and jungle pulp.",
            canonical_url=books_url,
            json_ld=books_json_ld,
            content_html=books_content,
            active_target="books",
            engine=self.engine
        ))

        # 2. /authors/index.html
        authors_url = f"{SITE_URL}/authors/"
        self.sitemap_urls["pages"].append({"loc": authors_url, "lastmod": CURRENT_DATE, "changefreq": "weekly", "priority": "0.9"})
        authors_cards = []
        for slug, a in self.engine.authors.items():
            authors_cards.append(f"""
            <a href="/authors/{slug}/" class="directory-card">
              <h3>{escape_html(a['name'])}</h3>
              <p>{escape_html(a['bio'][:140])}...</p>
              <div class="card-footer">
                <span>{a['books_count']} Ebooks Available</span>
                <span>View Bibliography &rarr;</span>
              </div>
            </a>
            """)
        authors_content = f"""
        <section class="hero">
          <div class="hero-badge">✍️ Master Pulp Storytellers</div>
          <h1>Pulp Fiction Authors Directory</h1>
          <p>Explore the celebrated literary giants and vintage paperback authors behind our classic pulp fiction catalog.</p>
        </section>
        <div class="directory-grid">
          {"".join(authors_cards)}
        </div>
        """
        self.write_page("authors/index.html", render_base_html(
            title="Pulp Fiction Authors Directory | Softcover Books",
            meta_desc="Discover the legendary pulp fiction authors behind our vintage catalog, including F.A. Venter, Gerrie Radlof, Braam le Roux, and Sandbergh Beyers.",
            canonical_url=authors_url,
            json_ld={"@context": "https://schema.org", "@type": "CollectionPage", "name": "Pulp Fiction Authors", "url": authors_url},
            content_html=authors_content,
            active_target="authors",
            engine=self.engine
        ))

        # 3. /genres/index.html
        genres_url = f"{SITE_URL}/genres/"
        self.sitemap_urls["pages"].append({"loc": genres_url, "lastmod": CURRENT_DATE, "changefreq": "weekly", "priority": "0.9"})
        genres_cards = []
        for slug, g in self.engine.genres.items():
            genres_cards.append(f"""
            <a href="/genres/{slug}/" class="directory-card">
              <h3>{escape_html(g['name'])}</h3>
              <p>{escape_html(g['tagline'])}</p>
              <div class="card-footer">
                <span>{g['books_count']} Titles</span>
                <span>Explore Genre &rarr;</span>
              </div>
            </a>
            """)
        genres_content = f"""
        <section class="hero">
          <div class="hero-badge">🏷️ Categorized Taxonomy</div>
          <h1>Pulp Fiction Genres &amp; Subgenres</h1>
          <p>Browse by genre: French Foreign Legion military action, pirate swashbucklers, hardboiled 1950s crime noir, safari mysteries, and retro sci-fi space operas.</p>
        </section>
        <div class="directory-grid">
          {"".join(genres_cards)}
        </div>
        """
        self.write_page("genres/index.html", render_base_html(
            title="Pulp Fiction Genres & Categories | Softcover Books",
            meta_desc="Browse our complete directory of classic pulp fiction genres and subgenres. Foreign Legion, pirates, detectives, jungle action, and space opera.",
            canonical_url=genres_url,
            json_ld={"@context": "https://schema.org", "@type": "CollectionPage", "name": "Pulp Fiction Genres", "url": genres_url},
            content_html=genres_content,
            active_target="genres",
            engine=self.engine
        ))

        # 4. /themes/index.html
        themes_url = f"{SITE_URL}/themes/"
        self.sitemap_urls["pages"].append({"loc": themes_url, "lastmod": CURRENT_DATE, "changefreq": "weekly", "priority": "0.85"})
        themes_cards = []
        for slug, th in self.engine.themes.items():
            themes_cards.append(f"""
            <a href="/themes/{slug}/" class="directory-card">
              <h3>🎯 {escape_html(th['name'])}</h3>
              <p>{escape_html(th['tagline'])}</p>
              <div class="card-footer">
                <span>{th['books_count']} Ebooks</span>
                <span>Browse Theme &rarr;</span>
              </div>
            </a>
            """)
        themes_content = f"""
        <section class="hero">
          <div class="hero-badge">🎯 Niche Tropes &amp; Keywords</div>
          <h1>Pulp Fiction Niche Themes Directory</h1>
          <p>Explore specialized long-tail pulp themes: Private Eyes, Desert Caravans, Cannon Broadsides, Masked Jungle Adventurers, and Radio Drama Cliffhangers.</p>
        </section>
        <div class="directory-grid">
          {"".join(themes_cards)}
        </div>
        """
        self.write_page("themes/index.html", render_base_html(
            title="Pulp Fiction Niche Themes & Tropes | Softcover Books",
            meta_desc="Explore over 75+ niche pulp fiction themes and long-tail tropes. Private eyes, space opera, foreign legion, and lost cities.",
            canonical_url=themes_url,
            json_ld={"@context": "https://schema.org", "@type": "CollectionPage", "name": "Pulp Fiction Themes", "url": themes_url},
            content_html=themes_content,
            active_target="themes",
            engine=self.engine
        ))

        # 5. /collections/index.html
        collections_url = f"{SITE_URL}/collections/"
        self.sitemap_urls["pages"].append({"loc": collections_url, "lastmod": CURRENT_DATE, "changefreq": "daily", "priority": "0.95"})
        col_cards = []
        for col in self.engine.collections:
            col_cards.append(f"""
            <a href="/collections/{col['slug']}/" class="directory-card">
              <h3>⭐ {escape_html(col['title'])}</h3>
              <p>{escape_html(col['description'][:140])}...</p>
              <div class="card-footer">
                <span>{col['books_count']} Curated Titles</span>
                <span>View List &rarr;</span>
              </div>
            </a>
            """)
        col_content = f"""
        <section class="hero">
          <div class="hero-badge">⭐ Curated Reading Guides</div>
          <h1>Curated Thematic Pulp Fiction Collections</h1>
          <p>Browse our editorial reading lists, top-10 rankings, and buyer guides for vintage pulp fiction ebooks.</p>
        </section>
        <div class="directory-grid">
          {"".join(col_cards)}
        </div>
        """
        self.write_page("collections/index.html", render_base_html(
            title="Curated Pulp Fiction Collections & Reading Guides | Softcover Books",
            meta_desc="Discover over 500+ curated thematic pulp fiction lists, rankings, and reading guides. Find your next favorite retro adventure.",
            canonical_url=collections_url,
            json_ld={"@context": "https://schema.org", "@type": "CollectionPage", "name": "Curated Collections", "url": collections_url},
            content_html=col_content,
            active_target="collections",
            engine=self.engine
        ))

        # 6. /series/index.html
        series_url = f"{SITE_URL}/series/"
        self.sitemap_urls["pages"].append({"loc": series_url, "lastmod": CURRENT_DATE, "changefreq": "weekly", "priority": "0.95"})
        series_cards = []
        for slug, s in sorted(self.engine.series.items(), key=lambda x: -x[1]["books_count"]):
            series_cards.append(f"""
            <a href="/series/{slug}/" class="directory-card">
              <h3>📖 {escape_html(s['name'])}</h3>
              <p>{escape_html(strip_markdown(s['description'])[:140])}...</p>
              <div class="card-footer">
                <span>{s['books_count']} Books in Series</span>
                <span>View Reading Order &rarr;</span>
              </div>
            </a>
            """)
        series_content = f"""
        <section class="hero">
          <div class="hero-badge">📖 Complete Series Archive</div>
          <h1>Pulp Fiction Book Series Directory</h1>
          <p>Explore all {len(self.engine.series)} classic pulp fiction book series in complete chronological reading order. Desert foreign legion sagas, pirate epics, jungle adventures, and detective thrillers.</p>
        </section>
        <div class="directory-grid">
          {"".join(series_cards)}
        </div>
        """
        self.write_page("series/index.html", render_base_html(
            title="Pulp Fiction Book Series Directory & Reading Lists | Softcover Books",
            meta_desc=f"Explore all {len(self.engine.series)} classic vintage pulp fiction book series. Browse complete reading orders, cover art, and digital editions.",
            canonical_url=series_url,
            json_ld={"@context": "https://schema.org", "@type": "CollectionPage", "name": "Pulp Fiction Book Series", "url": series_url},
            content_html=series_content,
            active_target="series",
            engine=self.engine
        ))

    def build_homepage(self):
        """Generate high-converting, premium Homepage (/index.html)."""
        print("Generating Main Homepage...")
        home_url = f"{SITE_URL}/"
        # Add Homepage to primary pages sitemap with top priority
        self.sitemap_urls["pages"].insert(0, {"loc": home_url, "lastmod": CURRENT_DATE, "changefreq": "daily", "priority": "1.0"})

        featured_books = self.engine.books[:12]
        top_collections = self.engine.collections[:8]
        top_series = sorted(self.engine.series.values(), key=lambda x: -x["books_count"])[:6]

        content_html = f"""
        <section class="hero">
          <div class="hero-badge">🐆 Vintage Pulp Fiction Ebook Library</div>
          <h1>Classic Pulp Fiction Ebooks</h1>
          <p>Welcome to the ultimate digital archive of vintage pulp fiction. Discover over 300+ action-packed novels across French Foreign Legion warfare, pirate swashbucklers, hardboiled noir crime, and untamed jungle adventures.</p>
          
          <form action="/books/" method="get" class="pseo-search-container" role="search" style="margin-top:2rem;">
            <svg class="pseo-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input type="search" name="q" id="pseo-search" class="pseo-search-input" placeholder="Search 300+ titles, authors, or genres..." autocomplete="off">
            <div id="search-dropdown" class="search-dropdown" style="display:none;" aria-expanded="false"></div>
          </form>
          <div class="hero-cta-row">
            <a href="https://amzn.to/4qiRkFR" target="_blank" rel="noopener noreferrer sponsored nofollow" id="amazon-author-page-btn" style="display:inline-flex; align-items:center; gap:0.6rem; background:#FF9900; color:#111; font-weight:700; font-size:0.95rem; letter-spacing:0.01em; padding:0.75rem 1.6rem; border-radius:8px; text-decoration:none; box-shadow:0 2px 8px rgba(255,153,0,0.25);">
              &#128218; Amazon Author Page &#8211; 277 Pulp Fiction Ebooks
            </a>
            <a href="/panther-reader.html" id="panther-reader-btn">
              <span class="panther-cta-icon" aria-hidden="true">🐾</span>
              <span>Free Panther eBook Reader</span>
              <span class="panther-cta-arrow" aria-hidden="true">&rarr;</span>
            </a>
          </div>
        </section>

        <div class="stats-banner">
          <div class="stat-card">
            <span class="stat-number">{len(self.engine.books)}</span>
            <span class="stat-label">Pulp Ebooks</span>
          </div>
          <div class="stat-card">
            <span class="stat-number">{len(self.engine.series)}</span>
            <span class="stat-label">Book Series</span>
          </div>
          <div class="stat-card">
            <span class="stat-number">{len(self.engine.authors)}</span>
            <span class="stat-label">Pulp Authors</span>
          </div>
          <div class="stat-card">
            <span class="stat-number">{len(self.engine.genres)}</span>
            <span class="stat-label">Genres &amp; Subgenres</span>
          </div>
        </div>

        <!-- Featured Book Series -->
        <section style="margin-bottom:3.5rem;">
          <div class="section-header-row">
            <h2>Popular Pulp Fiction Book Series</h2>
            <a href="/series/" style="font-weight:700; font-size:0.9rem;">All {len(self.engine.series)} Series &rarr;</a>
          </div>
          <div class="directory-grid">
            {"".join([f'''
            <a href="/series/{s["slug"]}/" class="directory-card">
              <h3>📖 {escape_html(s["name"])}</h3>
              <p>{escape_html(strip_markdown(s["description"])[:130])}...</p>
              <div class="card-footer">
                <span>{s["books_count"]} Books in Series</span>
                <span>View Reading Order &rarr;</span>
              </div>
            </a>
            ''' for s in top_series])}
          </div>
        </section>

        <!-- Featured Collections -->
        <section style="margin-bottom:3.5rem;">
          <div class="section-header-row">
            <h2>Curated Reading Lists &amp; Buyer Guides</h2>
            <a href="/collections/" style="font-weight:700; font-size:0.9rem;">All Guides &rarr;</a>
          </div>
          <div class="directory-grid">
            {"".join([f'''
            <a href="/collections/{c["slug"]}/" class="directory-card">
              <h3>⭐ {escape_html(c["title"])}</h3>
              <p>{escape_html(c["description"][:130])}...</p>
              <div class="card-footer">
                <span>{c["books_count"]} Titles</span>
                <span>Read Guide &rarr;</span>
              </div>
            </a>
            ''' for c in top_collections])}
          </div>
        </section>

        <!-- Featured Books Grid -->
        <section style="margin-bottom:3.5rem;">
          <div class="section-header-row">
            <h2>Popular Pulp Fiction Ebooks</h2>
            <a href="/books/" style="font-weight:700; font-size:0.9rem;">Browse All {len(self.engine.books)} &rarr;</a>
          </div>
          <div class="product-grid">
            {"".join([render_book_card(b) for b in featured_books])}
          </div>
        </section>

        <!-- Top Authors Section -->
        <section style="margin-bottom:3.5rem;">
          <div class="section-header-row">
            <h2>Featured Master Authors</h2>
            <a href="/authors/" style="font-weight:700; font-size:0.9rem;">All Authors &rarr;</a>
          </div>
          <div class="directory-grid">
            {"".join([f'''
            <a href="/authors/{a["slug"]}/" class="directory-card">
              <h3>{escape_html(a["name"])}</h3>
              <p>{escape_html(a["bio"][:140])}...</p>
              <div class="card-footer">
                <span>{a["books_count"]} Ebooks</span>
                <span>Explore Author &rarr;</span>
              </div>
            </a>
            ''' for a in list(self.engine.authors.values())[:4]])}
          </div>
        </section>
        """

        json_ld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebSite",
                    "@id": f"{home_url}#website",
                    "url": home_url,
                    "name": SITE_NAME,
                    "description": DEFAULT_DESCRIPTION,
                    "publisher": {
                        "@type": "Organization",
                        "name": PUBLISHER_NAME,
                        "logo": {"@type": "ImageObject", "url": PUBLISHER_LOGO}
                    },
                    "potentialAction": {
                        "@type": "SearchAction",
                        "target": f"{SITE_URL}/books/?q={{search_term_string}}",
                        "query-input": "required name=search_term_string"
                    }
                },
                {
                    "@type": "Organization",
                    "@id": f"{home_url}#organization",
                    "name": PUBLISHER_NAME,
                    "url": home_url,
                    "logo": PUBLISHER_LOGO
                }
            ]
        }

        html = render_base_html(
            title="Vintage Pulp Fiction Ebooks | Softcover Books",
            meta_desc=DEFAULT_DESCRIPTION,
            canonical_url=home_url,
            json_ld=json_ld,
            content_html=content_html,
            active_target="home",
            engine=self.engine
        )
        self.write_page("index.html", html)

    def build_404_page(self):
        """Generate branded, SEO-friendly 404 error page."""
        print("Generating 404.html...")
        url = f"{SITE_URL}/404.html"
        content_html = f"""
        <section class="hero" style="text-align:center; padding:4rem 1.5rem;">
          <div class="hero-badge">⚠️ 404 - Page Not Found</div>
          <h1>Vintage Pulp Page Not Found</h1>
          <p style="max-width:600px; margin:0 auto 2rem auto;">
            The vintage pulp novel or reading guide you are looking for may have moved, been renamed, or is currently out of catalog. Explore over 300+ classic pulp ebooks below.
          </p>
          <form action="/books/" method="get" class="pseo-search-container" role="search" style="margin:0 auto 2rem auto; max-width:600px;">
            <svg class="pseo-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input type="search" name="q" id="pseo-search" class="pseo-search-input" placeholder="Search 300+ titles, authors, or genres..." autocomplete="off">
          </form>
          <div style="display:flex; justify-content:center; gap:1rem; flex-wrap:wrap; margin-top:1.5rem;">
            <a href="/" class="btn btn-primary" style="display:inline-flex; align-items:center; gap:0.5rem; background:var(--accent-red); color:#fff; padding:0.75rem 1.5rem; border-radius:6px; font-weight:700; text-decoration:none;">🏠 Back to Homepage</a>
            <a href="/books/" class="btn btn-secondary" style="display:inline-flex; align-items:center; gap:0.5rem; background:var(--bg-surface); border:1px solid var(--border-strong); color:var(--text-main); padding:0.75rem 1.5rem; border-radius:6px; font-weight:700; text-decoration:none;">📚 Browse All Books</a>
            <a href="/series/" class="btn btn-secondary" style="display:inline-flex; align-items:center; gap:0.5rem; background:var(--bg-surface); border:1px solid var(--border-strong); color:var(--text-main); padding:0.75rem 1.5rem; border-radius:6px; font-weight:700; text-decoration:none;">📖 Book Series</a>
          </div>
        </section>
        """
        html = render_base_html(
            title="Page Not Found | Softcover Books",
            meta_desc="The requested page could not be found. Search over 300+ classic vintage pulp fiction ebooks on Softcover Books.",
            canonical_url=url,
            json_ld={"@context": "https://schema.org", "@type": "WebPage", "name": "Page Not Found", "url": url},
            content_html=content_html,
            active_target="home",
            engine=self.engine,
            is_404=True
        )
        self.write_page("404.html", html)
        self.write_page("public/404.html", html)

    def build_sitemaps(self):
        """Generate Chunked XML Sitemaps (/sitemap.xml index + sub-sitemaps) with real content-hash lastmod."""
        print("Generating Chunked XML Sitemaps...")

        cache_path = os.path.join(self.out_dir, ".sitemap_lastmod_cache.json")
        lastmod_cache = {}
        if os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    lastmod_cache = json.load(f)
            except Exception:
                lastmod_cache = {}

        def get_real_lastmod(loc_url):
            rel = loc_url.replace(SITE_URL, "").strip("/")
            fp = os.path.join(self.out_dir, "index.html" if not rel else os.path.join(rel, "index.html"))
            if not os.path.exists(fp):
                return CURRENT_DATE
            with open(fp, "rb") as f:
                content_hash = hashlib.md5(f.read()).hexdigest()
            cached = lastmod_cache.get(loc_url)
            if cached and cached.get("hash") == content_hash:
                return cached["lastmod"]
            lastmod_cache[loc_url] = {"hash": content_hash, "lastmod": CURRENT_DATE}
            return CURRENT_DATE

        # Sub-sitemaps
        sub_sitemaps = [
            ("sitemap-pages.xml", self.sitemap_urls["pages"]),
            ("sitemap-books.xml", self.sitemap_urls["books"]),
            ("sitemap-series.xml", self.sitemap_urls["series"]),
            ("sitemap-authors.xml", self.sitemap_urls["authors"]),
            ("sitemap-genres.xml", self.sitemap_urls["genres"]),
            ("sitemap-themes.xml", self.sitemap_urls["themes"]),
            ("sitemap-collections.xml", self.sitemap_urls["collections"]),
        ]

        for fname, urls in sub_sitemaps:
            xml_lines = [
                '<?xml version="1.0" encoding="UTF-8"?>',
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            ]
            for u in urls:
                real_lastmod = get_real_lastmod(u["loc"])
                xml_lines.append("  <url>")
                xml_lines.append(f"    <loc>{escape_html(u['loc'])}</loc>")
                xml_lines.append(f"    <lastmod>{real_lastmod}</lastmod>")
                xml_lines.append(f"    <changefreq>{u['changefreq']}</changefreq>")
                xml_lines.append(f"    <priority>{u['priority']}</priority>")
                xml_lines.append("  </url>")
            xml_lines.append("</urlset>")
            xml_content = "\n".join(xml_lines)

            # Write to both root and public/
            self.write_page(fname, xml_content)
            self.write_page(f"public/{fname}", xml_content)

        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(lastmod_cache, f, indent=2)

        # Sitemap Index
        index_lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        ]
        for fname, _ in sub_sitemaps:
            index_lines.append("  <sitemap>")
            index_lines.append(f"    <loc>{SITE_URL}/{fname}</loc>")
            index_lines.append(f"    <lastmod>{CURRENT_DATE}</lastmod>")
            index_lines.append("  </sitemap>")
        index_lines.append("</sitemapindex>")
        index_content = "\n".join(index_lines)

        self.write_page("sitemap.xml", index_content)
        self.write_page("public/sitemap.xml", index_content)

    def build_robots_txt(self):
        """Generate search-engine-ready robots.txt."""
        print("Generating robots.txt...")
        robots_content = f"""# robots.txt for {SITE_URL}/
# Default: allow search engines, AI search/fetchers, approved AI training
# (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended, Meta-ExternalAgent),
# and AhrefsBot / SemrushBot.
User-agent: *
Allow: /
Disallow: /cdn-cgi/

# Block aggressive / bulk-dataset AI crawlers
User-agent: Bytespider
Disallow: /

User-agent: CCBot
Disallow: /

# Block unnecessary commercial SEO / scraping crawlers
User-agent: BLEXBot
Disallow: /

User-agent: MJ12bot
Disallow: /

User-agent: DotBot
Disallow: /

User-agent: DataForSeoBot
Disallow: /

Sitemap: {SITE_URL}/sitemap.xml
"""
        self.write_page("robots.txt", robots_content)
        self.write_page("public/robots.txt", robots_content)

    def build_verification_files(self):
        """Ensure search engine verification files are in place."""
        print("Ensuring verification files...")
        key = "bc56a5896c0f4892bb71c444fc8123eb"
        self.write_page(f"{key}.txt", key)
        self.write_page(f"public/{key}.txt", key)
        dist_dir = os.path.join(self.out_dir, "dist")
        if os.path.exists(dist_dir):
            self.write_page(f"dist/{key}.txt", key)

    def build_redirects(self):
        """Generate Cloudflare Pages _redirects file for canonicalization and legacy slugs."""
        print("Generating _redirects...")
        collection_slugs = {c["slug"]: c for c in self.engine.collections}
        redirects = []

        # 1. Author redirects
        redirects.append(("/authors/a-p-du-plessis/", "/authors/andreas-du-plessis/"))
        redirects.append(("/authors/ap-du-plessis/", "/authors/andreas-du-plessis/"))

        # 2. Legacy book redirects (including diacritic fixes)
        legacy_books = [
            ("/books/aasvo-ls-van-die-kalahari/", "/books/aasvoels-van-die-kalahari/"),
            ("/books/aasvo-ls-van-die-see/", "/books/aasvoels-van-die-see/"),
            ("/books/die-p-rel-van-malsia/", "/books/die-perel-van-malsia/"),
            ("/books/die-buiter-se-vier/", "/books/die-buiter-seevier/"),
            ("/books/droster-in-algeri/", "/books/droster-in-algerie/"),
        ]
        redirects.extend(legacy_books)

        # 3. Explicit 301 Redirects for Orphaned Collection URLs & Historical Broken Targets
        orphaned_collections = [
            ("/collections/best-wilderness-bushveld-safari-ebooks-on-amazon-kindle/", "/collections/best-wilderness-bushveld-safari-ebooks-on-amazon/"),
            ("/collections/must-read-revolver-shootout-action-thrillers-for-kindle/", "/collections/best-revolver-shootout-action-ebooks-on-amazon/"),
            ("/collections/must-read-revolver-shootout-action-thrillers/", "/collections/best-revolver-shootout-action-ebooks-on-amazon/"),
            ("/collections/top-10-retro-sci-fi-space-opera-pulp-fiction-classics/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"),
            ("/collections/top-10-pulp-fiction-masterpieces-pulp-fiction-classics/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"),
            ("/collections/cheap-fast-paced-pulp-mysteries-ebooks-under-5-on-amazon/", "/collections/best-fast-paced-pulp-mysteries-ebooks-on-amazon/"),
            ("/collections/cheap-fast-paced-pulp-mysteries-ebooks-under-10-on-amazon/", "/collections/best-fast-paced-pulp-mysteries-ebooks-on-amazon/"),
            ("/collections/cheap-treasure-hunting-pulp-stories-ebooks-under-5-on-amazon/", "/collections/best-treasure-hunting-pulp-stories-ebooks-on-amazon/"),
            ("/collections/cheap-treasure-hunting-pulp-stories-ebooks-under-10-on-amazon/", "/collections/best-treasure-hunting-pulp-stories-ebooks-on-amazon/"),
            ("/collections/cheap-cape-frontier-vigilante-ebooks-under-5-on-amazon/", "/collections/best-cape-frontier-vigilante-ebooks-on-amazon/"),
            ("/collections/must-read-a-p-du-plessis-noir-detective-thrillers-for-kindle/", "/collections/best-andreas-du-plessis-noir-detective-ebooks-on-amazon/"),
            ("/collections/ultimate-guide-to-pulp-fiction-novellas-for-kindle-novels/", "/collections/best-pulp-fiction-novellas-ebooks-on-amazon/"),
            ("/collections/must-read-treasure-hunting-pulp-stories-thrillers-for-kindle/", "/collections/best-treasure-hunting-pulp-stories-ebooks-on-amazon/"),
            ("/collections/must-read-retro-sci-fi-space-opera-thrillers-for-kindle/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"),
            ("/collections/top-10-a-p-du-plessis-noir-detective-pulp-fiction-classics/", "/collections/best-andreas-du-plessis-noir-detective-ebooks-on-amazon/"),
            ("/collections/action-packed-a-p-du-plessis-noir-detective-stories-for-fast-reading/", "/collections/best-andreas-du-plessis-noir-detective-ebooks-on-amazon/"),
            ("/collections/action-packed-pulp-fiction-novellas-for-kindle-stories-for-fast-reading/", "/collections/best-pulp-fiction-novellas-ebooks-on-amazon/"),
            ("/collections/best-underworld-smuggling-rings-ebooks-on-amazon-kindle/", "/collections/best-underworld-smuggling-rings-ebooks-on-amazon/"),
        ]
        redirects.extend(orphaned_collections)

        # 4. Legacy theme redirects
        legacy_themes = [
            ("/themes/namib/", "/themes/sahara-desert-peril/"),
            ("/themes/namib-desert-peril/", "/themes/sahara-desert-peril/"),
            ("/themes/kalahari/", "/themes/sahara-vultures/"),
            ("/themes/kalahari-vultures/", "/themes/sahara-vultures/"),
            ("/themes/gold-of-monomotapa/", "/themes/jungle-leopard-companions/"),
            ("/themes/bush-pilots/", "/themes/south-african-westerns/"),
            ("/themes/underworld-syndicates/", "/themes/sahara-western-action/"),
            ("/themes/man-eating-beasts/", "/themes/masked-jungle-adventurer/"),
            ("/themes/aviation/", "/themes/lowveld-westerns/"),
            ("/themes/aviation-action/", "/themes/lowveld-westerns/"),
            ("/themes/ai-rebellion/", "/themes/ai-created-fiction/"),
            ("/themes/cybernetic-intrigue/", "/themes/ai-created-fiction/"),
            ("/themes/high-tech-warfare/", "/themes/ai-created-fiction/"),
            ("/themes/futuristic-dystopia/", "/themes/ai-created-fiction/"),
            ("/themes/cosmic-mystery/", "/themes/ai-created-fiction/"),
            ("/themes/distant-galaxies/", "/themes/ai-created-fiction/"),
            ("/themes/space-opera/", "/themes/ai-created-fiction/"),
        ]
        redirects.extend(legacy_themes)

        # 4b. Deleted subgenres redirected to parent Popular Genres (Oct 2026)
        deleted_subgenres = [
            ("/genres/military-pulp/", "/genres/desert-adventure-foreign-legion/"),
            ("/genres/french-foreign-legion/", "/genres/desert-adventure-foreign-legion/"),
            ("/genres/survival-action/", "/genres/desert-adventure-foreign-legion/"),
            ("/genres/historical-adventure/", "/genres/desert-adventure-foreign-legion/"),
            ("/genres/high-seas-adventure/", "/genres/pirate-high-seas-swashbuckler/"),
            ("/genres/naval-fiction/", "/genres/pirate-high-seas-swashbuckler/"),
            ("/genres/swashbuckler/", "/genres/pirate-high-seas-swashbuckler/"),
            ("/genres/historical-action/", "/genres/pirate-high-seas-swashbuckler/"),
            ("/genres/vigilante-pulp/", "/genres/masked-rogue-highwayman/"),
            ("/genres/cape-frontier-action/", "/genres/masked-rogue-highwayman/"),
            ("/genres/historical-romance-intrigue/", "/genres/masked-rogue-highwayman/"),
            ("/genres/rebellion-thriller/", "/genres/masked-rogue-highwayman/"),
            ("/genres/african-wilderness-pulp/", "/genres/jungle-adventure-lost-worlds/"),
            ("/genres/lost-civilizations/", "/genres/jungle-adventure-lost-worlds/"),
            ("/genres/feral-hero-action/", "/genres/jungle-adventure-lost-worlds/"),
            ("/genres/safari-mystery/", "/genres/jungle-adventure-lost-worlds/"),
            ("/genres/1950s-crime-fiction/", "/genres/hardboiled-detective-noir-crime/"),
            ("/genres/undercover-thriller/", "/genres/hardboiled-detective-noir-crime/"),
            ("/genres/police-procedural/", "/genres/hardboiled-detective-noir-crime/"),
            ("/genres/mystery-suspense/", "/genres/hardboiled-detective-noir-crime/"),
            ("/genres/lowveld-westerns/", "/genres/safari-bushveld-adventure/"),
            ("/genres/bushveld-thriller/", "/genres/safari-bushveld-adventure/"),
            ("/genres/wilderness-danger/", "/genres/safari-bushveld-adventure/"),
            ("/genres/african-expedition/", "/genres/safari-bushveld-adventure/"),
            ("/genres/western-short-stories/", "/genres/western-romance-pulp-anthologies/"),
            ("/genres/cowboy-action/", "/genres/western-romance-pulp-anthologies/"),
            ("/genres/short-story-anthologies/", "/genres/western-romance-pulp-anthologies/"),
            ("/genres/romantic-short-stories/", "/genres/western-romance-pulp-anthologies/"),
            ("/genres/pulp-romance/", "/genres/western-romance-pulp-anthologies/"),
            ("/genres/scary-western-horror-thrillers/", "/genres/western-romance-pulp-anthologies/"),
            ("/genres/classic-pulp/", "/genres/vintage-pulp-thriller-suspense/"),
            ("/genres/action-thriller/", "/genres/vintage-pulp-thriller-suspense/"),
            ("/genres/mens-adventure/", "/genres/vintage-pulp-thriller-suspense/"),
            ("/genres/vintage-suspense/", "/genres/vintage-pulp-thriller-suspense/"),
        ]
        redirects.extend(deleted_subgenres)

        # 5. Old static collections
        old_static = [
            ("Best Retro Crime Fiction on Amazon Kindle", "best-retro-crime-fiction-on-amazon"),
            ("Short Pulp Stories under $3", "short-pulp-stories-under-10"),
            ("Short Pulp Stories under $5", "short-pulp-stories-under-10"),
            ("Top 10 Classic Foreign Legion Novels on Kindle", "top-10-classic-foreign-legion-novels"),
            ("Ultimate Pirate Pulp Adventure Ebooks on Kindle", "ultimate-pirate-pulp-adventure-ebooks"),
            ("Vintage African Jungle Adventure Novels on Kindle", "vintage-african-jungle-adventure-novels"),
            ("Top Swashbuckling Rogue & Highwayman Stories on Amazon Kindle", "top-swashbuckling-rogue-highwayman-stories"),
            ("Best 1950s Vintage Mystery Novels for Kindle", "best-1950s-vintage-mystery-novels"),
            ("Top 20 Afrikaans Pulp Fiction Ebooks on Kindle", "top-20-afrikaans-pulp-fiction-ebooks"),
            ("Top 20 English Translated Pulp Fiction Masterpieces on Kindle", "top-20-english-translated-pulp-fiction-masterpieces"),
            ("Vintage Espionage Novels for Fans of Ian Fleming on Amazon Kindle", "vintage-espionage-novels-for-fans-of-ian-fleming"),
            ("Underground Noir Crime Paperbacks on Kindle", "underground-noir-crime-paperbacks"),
        ]
        for old_t, target_slug in old_static:
            old_slug = slugify(old_t)
            if target_slug in collection_slugs:
                redirects.append((f"/collections/{old_slug}/", f"/collections/{target_slug}/"))

        # 6. Programmatic historical variations
        old_intents_patterns = [
            ("Best {} Ebooks on Amazon Kindle", "best-{}-ebooks-on-amazon"),
            ("Must-Read {} Thrillers for Kindle", "must-read-{}-thrillers"),
            ("Ultimate Guide to {} Novels on Kindle", "ultimate-guide-to-{}-novels"),
            ("Ultimate Guide to {} Novels", "ultimate-guide-to-{}-novels"),
            ("Essential {} Vintage Paperbacks on Amazon Kindle", "essential-{}-vintage-paperbacks"),
            ("Essential {} Vintage Paperbacks", "essential-{}-vintage-paperbacks"),
            ("Cheap {} Ebooks Under $5 on Amazon", "cheap-{}-ebooks-under-10-on-amazon"),
            ("Cheap {} Ebooks Under $3 on Amazon", "cheap-{}-ebooks-under-10-on-amazon"),
            ("Action-Packed {} Stories for Fast Reading", "action-packed-{}-stories-for-fast-reading"),
            ("Classic {} Ebooks with Badass Protagonists", "classic-{}-ebooks-with-badass-protagonists"),
            ("Top Ranked {} Books for Pulp Fiction Fans", "top-ranked-{}-books-for-pulp-fiction-fans"),
            ("Best {} Novels for Vacation Reading", "best-{}-novels-for-vacation-reading"),
            ("Top 10 {} Novels on Kindle", "top-10-{}-pulp-fiction-classics"),
            ("Top 10 {} Pulp Fiction Classics on Kindle", "top-10-{}-pulp-fiction-classics"),
            ("Top 10 {} Pulp Fiction Classics", "top-10-{}-pulp-fiction-classics"),
        ]

        old_topics = [
            "French Foreign Legion", "Sahara Military Survival", "High Seas Pirate Action", "Swashbuckling Buccaneer",
            "Hardboiled Private Detective", "1950s Undercover Crime", "Cape Frontier Vigilante", "African Jungle Lost World",
            "Wilderness Bushveld Safari", "Retro Sci-Fi Space Opera", "Francois Alwyn Venter Adventure", "Gerrie Radlof Swashbuckler",
            "Braam le Roux Jungle Hero", "Sandbergh Beyers Military", "Andreas du Plessis Noir Detective", "Die Buiter Masked Robber",
            "Oloff the Pirate High Seas", "The Black Leopard African", "Wanderer Detective Sleuth", "SA Police Hardboiled Crime",
            "Red Ruby Maritime Adventure", "Jungle Hawk Bush Pilot", "Jungle Hawk Frontier Western", "Untamed Lowveld Safari Mystery",
            "Ryk Schoonraad Private Eye", "Afrikaans Vintage Ebooks", "English Translated Pulp Classics", "Desert Outpost Sieges",
            "Galleon Cannon Battles", "Midnight Sword Duels", "Underworld Smuggling Rings", "Diamond Syndicate Thrillers",
            "Lost Civilizations in Africa", "Revolver Shootout Action", "Vintage Pulp Box Sets", "Classic Dime Novel Ebooks",
            "Fast Paced Pulp Mysteries", "Treasure Hunting Pulp Stories", "Escape & Evasion Military Thrillers", "Escape Evasion Military Thrillers",
            "Men's Adventure Vintage Paperbacks", "Pulp Fiction Novellas for Kindle", "Pulp Fiction Novellas", "Cold War Spy Thrillers",
            "Vintage Crime Paperbacks", "Desert Caravan Romances", "High Seas Mutiny Novels", "Feral Hero Jungle Sagas",
            "Cape Colony Historical Swashbucklers", "Man Eating Beast Thrillers", "Bushveld Diamond Caches", "Retro AI and Cyber Thrillers",
            "Pulp Fiction Masterpieces on Kindle", "Pulp Fiction Masterpieces", "Skeleton Coast Survival Novels", "Kalahari Desert Espionage",
            "Daring Prison Break Pulp Stories", "Classic Highwayman Romances", "Bounty Hunter Drifter Pulp", "Ancient Relic Quest Ebooks",
            "Undercover Police Infiltration", "Vintage Maritime Ghost Ship Tales", "Radio Drama Style Cliffhangers", "Golden Age Paperback Thrillers"
        ]

        topic_mapping = {
            "Retro Sci-Fi Space Opera": "ai-stories",
            "Retro AI and Cyber Thrillers": "ai-stories",
            "Man Eating Beast Thrillers": "masked-jungle-adventurer",
            "Kalahari Desert Espionage": "sahara-vultures",
            "Pulp Fiction Novellas for Kindle": "pulp-fiction-novellas",
            "Pulp Fiction Masterpieces on Kindle": "pulp-fiction-masterpieces",
            "Jungle Hawk Bush Pilot": "jungle-hawk-frontier-western",
            "Escape Evasion Military Thrillers": "escape-evasion-military-thrillers",
            "A.P. du Plessis Noir Detective": "Andreas du Plessis Noir Detective",
        }

        for top in old_topics:
            for old_pat, target_pat in old_intents_patterns:
                old_title = old_pat.format(top)
                old_slug = slugify(old_title)
                
                mapped_topic = topic_mapping.get(top, top)
                if mapped_topic in ["ai-stories", "masked-jungle-adventurer", "sahara-vultures"]:
                    target_slug = slugify(target_pat.format("Pulp Fiction Masterpieces"))
                else:
                    target_slug = slugify(target_pat.format(mapped_topic))
                    
                if old_slug != target_slug:
                    if target_slug in collection_slugs:
                        redirects.append((f"/collections/{old_slug}/", f"/collections/{target_slug}/"))
                    elif old_slug in collection_slugs:
                        pass
                    else:
                        clean_target = old_slug.replace("-for-kindle", "").replace("-on-amazon-kindle", "-on-amazon").replace("-on-kindle", "").replace("-under-5-on-amazon", "-under-10-on-amazon")
                        if clean_target in collection_slugs:
                            redirects.append((f"/collections/{old_slug}/", f"/collections/{clean_target}/"))

        # Explicit overrides for remaining sci-fi collections & broken targets
        redirects.append(("/collections/action-packed-retro-sci-fi-space-opera-stories-for-fast-reading/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"))
        redirects.append(("/collections/action-packed-pulp-fiction-masterpieces-stories-for-fast-reading/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"))
        redirects.append(("/collections/ultimate-guide-to-retro-sci-fi-space-opera-novels/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"))
        redirects.append(("/collections/ultimate-guide-to-pulp-fiction-masterpieces-novels/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"))
        redirects.append(("/collections/best-retro-sci-fi-space-opera-novels-for-vacation-reading/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"))
        redirects.append(("/collections/best-pulp-fiction-masterpieces-novels-for-vacation-reading/", "/collections/best-pulp-fiction-masterpieces-ebooks-on-amazon/"))
        # 7. Add all redundant collection redirects (540 permutation variants redirected to primary guides)
        if hasattr(self.engine, "redundant_collection_redirects"):
            redirects.extend(self.engine.redundant_collection_redirects)

        # Deduplicate and format rules (normalized with trailing slash for Cloudflare Pages)
        seen_sources = set()
        redirect_rules = [
            "# Cloudflare Pages Redirect Rules",
            "# 301 Permanent Redirects for legacy routes, collections, themes, and authors"
        ]
        for src, dst in redirects:
            # Ensure trailing slash on dst if it's a directory path
            if not dst.endswith("/") and "." not in dst:
                dst = dst + "/"
            
            src_slash = src if src.endswith("/") or "." in src else src + "/"
            if src_slash not in seen_sources and src_slash != dst:
                seen_sources.add(src_slash)
                redirect_rules.append(f"{src_slash} {dst} 301")

        redirect_content = "\n".join(redirect_rules) + "\n"
        self.write_page("_redirects", redirect_content)
        self.write_page("public/_redirects", redirect_content)
        if os.path.exists(os.path.join(self.out_dir, "dist")):
            self.write_page("dist/_redirects", redirect_content)

if __name__ == "__main__":
    website_dir = os.path.dirname(os.path.abspath(__file__))
    engine = PulpDataEngine(website_dir)
    builder = PSEOBuilder(engine, website_dir)
    builder.build_all()
