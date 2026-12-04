# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

from django.conf import settings

import hashlib
import functools
from bleach.css_sanitizer import CSSSanitizer
from bleach.sanitizer import Cleaner

import html5lib
from html5lib.serializer import HTMLSerializer


def _reorder_attributes(html):
    """bleach >=5 dropped the `_serialize` hook this used to patch, so the
    deterministic alphabetical attribute order this app's tests and history
    diffs rely on is now applied as a post-processing pass instead."""
    dom = html5lib.parseFragment(html, treebuilder="etree")
    walker = html5lib.treewalkers.getTreeWalker("etree")
    serializer = HTMLSerializer(quote_attr_values="always",
                                omit_optional_tags=False,
                                alphabetical_attributes=True)
    return serializer.render(walker(dom))

from django.core.cache import cache
from django.utils.encoding import force_bytes

from markdown import Markdown

from .extensions.autolink import AutolinkExtension
from .extensions.automail import AutomailExtension
from .extensions.semi_sane_lists import SemiSaneListExtension
from .extensions.strikethrough import StrikethroughExtension
from .extensions.wikilinks import WikiLinkExtension
from .extensions.emojify import EmojifyExtension
from .extensions.mentions import MentionsExtension
from .extensions.references import TaigaReferencesExtension
from .extensions.target_link import TargetBlankLinkExtension
from .extensions.refresh_attachment import RefreshAttachmentExtension

# Bleach configuration.
# bleach >=5 removed the module-level ALLOWED_TAGS/ALLOWED_ATTRIBUTES/ALLOWED_STYLES
# this used to mutate, so the full merged allowlist (bleach 4.x's own defaults plus
# taiga's additions) is spelled out explicitly here and passed to a Cleaner instance,
# instead of relying on whatever defaults a given bleach version ships with.
ALLOWED_TAGS = ["a", "abbr", "acronym", "b", "blockquote", "code", "em", "i", "li", "ol",
                "strong", "ul",
                "p", "table", "thead", "tbody", "th", "tr", "td", "h1",
                "h2", "h3", "h4", "h5", "h6", "div", "pre", "span",
                "hr", "dl", "dt", "dd", "sup", "img", "del", "br",
                "ins", "input", "label"]

ALLOWED_ATTRIBUTES = {
    "abbr": ["title"],
    "acronym": ["title"],
    "a": ["href", "title", "alt", "target"],
    "img": ["alt", "src"],
    "input": ["type", "checked"],
    "*": ["class", "style", "id"],
}

ALLOWED_PROTOCOLS = ["http", "https", "ftp", "mailto"]

# styles="background" previously allowed the sole CSS property "background" inside
# any allowed style="..." attribute; bleach >=5 requires an explicit CSSSanitizer
# (backed by tinycss2) to allow any style content through at all.
_CLEANER = Cleaner(tags=ALLOWED_TAGS,
                   attributes=ALLOWED_ATTRIBUTES,
                   protocols=ALLOWED_PROTOCOLS,
                   css_sanitizer=CSSSanitizer(allowed_css_properties=["background"]))


def _make_extensions_list(project=None):
    return ["pymdownx.tasklist",
            AutolinkExtension(),
            AutomailExtension(),
            SemiSaneListExtension(),
            StrikethroughExtension(),
            WikiLinkExtension(project),
            EmojifyExtension(),
            MentionsExtension(project=project),
            TaigaReferencesExtension(project),
            TargetBlankLinkExtension(),
            RefreshAttachmentExtension(project=project),
            "markdown.extensions.extra",
            "markdown.extensions.codehilite",
            "markdown.extensions.sane_lists",
            "markdown.extensions.toc",
            "markdown.extensions.nl2br"]

def _make_extension_configs():
    return {
        "pymdownx.tasklist": {
            "custom_checkbox": [
                True,
                "Add an empty label tag after the input tag to allow for custom styling"
            ]
        }
    }


import diff_match_patch


def cache_by_sha(func):
    @functools.wraps(func)
    def _decorator(project, text):
        if not settings.MDRENDER_CACHE_ENABLE:
            return func(project, text)

        # Avoid cache of too short texts
        if len(text) <= settings.MDRENDER_CACHE_MIN_SIZE:
            return func(project, text)

        sha1_hash = hashlib.sha1(force_bytes(text)).hexdigest()
        key = "mdrender/{}-{}".format(sha1_hash, project.id)

        # Try to get it from the cache
        cached = cache.get(key)
        if cached is not None:
            return cached

        returned_value = func(project, text)
        cache.set(key, returned_value, timeout=settings.MDRENDER_CACHE_TIMEOUT)
        return returned_value

    return _decorator


def _get_markdown(project):
    extensions = _make_extensions_list(project=project)
    extension_configs = _make_extension_configs()
    md = Markdown(extensions=extensions, extension_configs=extension_configs)
    md.extracted_data = {"mentions": [], "references": []}
    return md


@cache_by_sha
def render(project, text):
    md = _get_markdown(project)
    return _reorder_attributes(_CLEANER.clean(md.convert(text)))


def render_and_extract(project, text):
    md = _get_markdown(project)
    result = _reorder_attributes(_CLEANER.clean(md.convert(text)))
    return (result, md.extracted_data)


class DiffMatchPatch(diff_match_patch.diff_match_patch):
    def diff_pretty_html(self, diffs):
        def _sanitize_text(text):
            return (text.replace("&", "&amp;").replace("<", "&lt;")
                        .replace(">", "&gt;").replace("\n", "<br />"))

        def _split_long_text(text, idx, size):
            splited_text = text.split()

            if len(splited_text) > 25:
                if idx == 0:
                    # The first is (...)text
                    first = ""
                else:
                    first = " ".join(splited_text[:10])

                if idx != 0 and idx == size - 1:
                    # The last is text(...)
                    last = ""
                else:
                    last = " ".join(splited_text[-10:])

                return "{}(...){}".format(first, last)
            return text

        size = len(diffs)
        html = []
        for idx, (op, data) in enumerate(diffs):
            if op == self.DIFF_INSERT:
                text = _sanitize_text(data)
                html.append("<ins style=\"background:#e6ffe6;\">{}</ins>".format(text))
            elif op == self.DIFF_DELETE:
                text = _sanitize_text(data)
                html.append("<del style=\"background:#ffe6e6;\">{}</del>".format(text))
            elif op == self.DIFF_EQUAL:
                text = _split_long_text(_sanitize_text(data), idx, size)
                html.append("<span>{}</span>".format(text))

        return "".join(html)


def get_diff_of_htmls(html1, html2):
    diffutil = DiffMatchPatch()
    diffs = diffutil.diff_main(html1 or "", html2 or "")
    diffutil.diff_cleanupSemantic(diffs)
    return diffutil.diff_pretty_html(diffs)


__all__ = ["render", "get_diff_of_htmls", "render_and_extract"]
