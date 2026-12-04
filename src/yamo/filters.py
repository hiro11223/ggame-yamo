"""カテゴリ条件による絞り込み（StoreQuery で取得した詳細に対して適用）。

タグの必須・除外は StoreQuery 側で済ませているので、ここでは扱わない。
(通過したか, 落ちた理由) を返す。
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from .config import CategoryConfig, DefaultsConfig


def review_match(positive: int, negative: int, cat: CategoryConfig) -> tuple[bool, str]:
    f = cat.filters
    total = positive + negative
    if f.reviews.min is not None and total < f.reviews.min:
        return False, "レビュー数不足"
    if f.reviews.max is not None and total > f.reviews.max:
        return False, "レビュー数過多"
    if f.min_positive_ratio is not None:
        if total == 0 or positive / total < f.min_positive_ratio:
            return False, "好評率不足"
    return True, ""


def keyword_match(details: dict[str, Any], cat: CategoryConfig) -> bool:
    """steam.keywords_any があれば、タイトルか英語の短い説明文にどれかを含むか。指定なしなら常に True。"""
    words = cat.steam.keywords_any if cat.steam else []
    if not words:
        return True
    text = f"{details.get('name') or ''}\n{details.get('short_description') or ''}".lower()
    return any(w in text for w in words)


def final_filter(
    details: dict[str, Any],
    positive: int,
    negative: int,
    cat: CategoryConfig,
    defaults: DefaultsConfig,
) -> tuple[bool, str]:
    f = cat.filters
    if details.get("unavailable"):
        return False, "ストア情報なし"
    if details.get("type") not in (None, "game"):
        return False, f"種別 {details.get('type')}"
    if not keyword_match(details, cat):
        return False, "キーワード不一致"
    ok, why = review_match(positive, negative, cat)
    if not ok:
        return ok, why
    price = details.get("price_jpy")
    if f.max_price_jpy is not None:
        if price is None:
            return False, "価格不明"
        if price > f.max_price_jpy:
            return False, "価格上限超過"
    if f.require_demo and not details.get("has_demo"):
        return False, "デモなし"
    langs = f.languages_any if f.languages_any is not None else defaults.languages_any
    if langs:
        have = details.get("languages") or {}
        if not any(have.get(lang) for lang in langs):
            return False, "対応言語外"
    if details.get("coming_soon") and not defaults.include_coming_soon:
        return False, "未発売"
    after = f.release_after or defaults.release_after
    rd = details.get("release_date")
    if after and rd:
        try:
            if dt.date.fromisoformat(rd) < after:
                return False, "発売日が古い"
        except ValueError:
            pass
    return True, ""


def itch_filter(record: dict[str, Any], cat: CategoryConfig, defaults: DefaultsConfig) -> tuple[bool, str]:
    """itch 作品の条件。レビュー・対応言語は RSS から分からないので見ない。"""
    f = cat.filters
    if f.max_price_jpy is not None:
        price = record.get("price_jpy")
        if price is None:
            return False, "価格不明"
        if price > f.max_price_jpy:
            return False, "価格上限超過"
    if f.require_demo:
        return False, "デモ不明"
    after = f.release_after or defaults.release_after
    published = record.get("published")
    if after and published:
        try:
            if dt.date.fromisoformat(published[:10]) < after:
                return False, "発売日が古い"
        except ValueError:
            pass
    return True, ""
