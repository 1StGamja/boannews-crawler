"""
보안뉴스 '취약점 경고 및 보안 업데이트' 게시판 크롤러.

대상 URL : https://www.boannews.com/media/s_list.asp?skind=5

HTML 구조 (확인일: 2026-02-18)
- 목록 페이지:
  - URL 파라미터 : Page=N, skind=5
  - 기사 컨테이너: div.news_list
    - URL+썸네일:  첫 번째 a[href*="idx="] > img.news_img
    - 제목:        span.news_txt 텍스트
    - 요약:        두 번째 a[href*="idx="] 텍스트
    - 기자+날짜:   span.news_writer 텍스트
                   형식 → "원병철 기자 | 2026년 02월 15일 11:47"
- 상세 페이지:
  - URL   : /media/view.asp?idx=NNNNN
  - 제목  : h1 태그 텍스트
  - 입력일: div#news_util01 텍스트 (형식: "입력 : 2026-02-15 11:47")
  - 본문  : div#news_content (이미지 img 태그 포함)
  - 기자명: a[href*="search=writer&find=기자명"] URL 파라미터 find= 값
  - 이메일: div#news_content 내 a[href^="mailto:"]
           (본문 말미 "[기자명(email@boannews.com)]" 형태)
"""

import logging
import random
import re
import time
from datetime import date, datetime
from typing import Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from models import Session, Article, init_db

logger = logging.getLogger(__name__)

BASE_URL = "https://www.boannews.com"
LIST_URL = f"{BASE_URL}/media/s_list.asp"
SKIND = "5"  # 취약점 경고 및 보안 업데이트 게시판

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/121.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": BASE_URL,
}

REQUEST_DELAY = 1.5       # 목록 페이지 요청 간 지연 (초)
DETAIL_DELAY_MIN = 1.0    # 상세 페이지 요청 최소 지연 (초)
DETAIL_DELAY_MAX = 3.0    # 상세 페이지 요청 최대 지연 (초)
MAX_RETRIES = 3           # HTTP 재시도 횟수
RETRY_DELAY = 5           # 재시도 대기 (초)

# 날짜 정규식
RE_KOREAN_DATE = re.compile(
    r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일\s+(\d{1,2}):(\d{2})"
)
RE_DETAIL_DATE = re.compile(
    r"입력\s*[:：]\s*(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})"
)
RE_IDX = re.compile(r"idx=(\d+)")


# ──────────────────────────── 유틸리티 ────────────────────────────

def _get(url: str, params: Optional[dict] = None) -> Optional[BeautifulSoup]:
    """GET 요청 후 BeautifulSoup 반환. 실패 시 None."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=20)
            resp.raise_for_status()
            # 보안뉴스는 EUC-KR 인코딩 사용
            resp.encoding = resp.apparent_encoding or "euc-kr"
            return BeautifulSoup(resp.text, "lxml")
        except requests.RequestException as e:
            logger.warning(
                "요청 실패 (시도 %d/%d): %s — %s", attempt, MAX_RETRIES, url, e
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
    return None


def _abs_url(href: str) -> str:
    """상대 URL을 절대 URL로 변환."""
    if not href:
        return ""
    if href.startswith("http"):
        return href
    return urljoin(BASE_URL, href)


def _text(tag) -> str:
    """태그 내 텍스트를 공백 정규화해 반환."""
    return tag.get_text(separator=" ", strip=True) if tag else ""


def _parse_korean_date(text: str) -> Optional[datetime]:
    """'YYYY년 MM월 DD일 HH:MM' 형식 → datetime."""
    m = RE_KOREAN_DATE.search(text)
    if m:
        try:
            y, mo, d, h, mi = map(int, m.groups())
            return datetime(y, mo, d, h, mi)
        except ValueError:
            pass
    return None


def _parse_detail_date(text: str) -> Optional[datetime]:
    """'입력 : YYYY-MM-DD HH:MM' 형식 → datetime."""
    m = RE_DETAIL_DATE.search(text)
    if m:
        try:
            return datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M")
        except ValueError:
            pass
    return None


def _extract_idx(href: str) -> Optional[str]:
    """URL에서 idx 값 추출."""
    m = RE_IDX.search(href)
    return m.group(1) if m else None


# ────────────────────────── 목록 페이지 파싱 ──────────────────────

def _parse_list_page(
    soup: BeautifulSoup, target_date: date
) -> tuple[list[dict], bool]:
    """
    목록 페이지를 파싱해 당일 기사 메타 정보를 수집한다.

    div.news_list 구조:
      - 첫 번째 <a>: href="view.asp?idx=NNN" → URL, 내부 img.news_img → 썸네일
      - span.news_txt: 기사 제목
      - 두 번째 <a>: 기사 요약 텍스트
      - span.news_writer: "기자명 | YYYY년 MM월 DD일 HH:MM"

    Returns:
        (today_articles, should_continue)
        - today_articles : 당일 기사 메타 리스트
        - should_continue: True 면 다음 페이지도 확인 필요
    """
    today_articles: list[dict] = []
    should_continue = True
    seen_ids: set[str] = set()

    news_items = soup.find_all("div", class_="news_list")
    if not news_items:
        logger.debug("목록 페이지에서 div.news_list 를 찾지 못함")
        return today_articles, False

    for item in news_items:
        # ── 기자+날짜 ──
        writer_tag = item.find("span", class_="news_writer")
        writer_text = _text(writer_tag)

        published_at = _parse_korean_date(writer_text)
        if not published_at:
            logger.debug("날짜 파싱 실패, 스킵: %s", writer_text[:50])
            continue

        post_date = published_at.date()
        if post_date < target_date:
            # 어제 이전 기사 → 다음 페이지 불필요
            should_continue = False
            break
        if post_date > target_date:
            # 미래 기사 → 스킵하되 계속
            continue

        # ── URL + 기사 ID ──
        first_link = item.find("a", href=RE_IDX)
        if not first_link:
            continue
        href = first_link.get("href", "")
        idx = _extract_idx(href)
        if not idx or idx in seen_ids:
            continue
        seen_ids.add(idx)
        article_url = _abs_url(href)

        # ── 썸네일 ──
        thumbnail_url = ""
        img = item.find("img", class_="news_img")
        if img and img.get("src"):
            thumbnail_url = _abs_url(img["src"])

        # ── 제목 ──
        title_tag = item.find("span", class_="news_txt")
        title = _text(title_tag)
        if not title:
            # fallback: 첫 번째 링크 텍스트
            title = first_link.get_text(strip=True)

        # ── 요약 ──
        # 두 번째 <a href="view.asp?idx=..."> 가 요약 텍스트 링크
        all_links = item.find_all("a", href=RE_IDX)
        summary = ""
        if len(all_links) >= 2:
            summary = all_links[1].get_text(separator=" ", strip=True)

        # ── 기자명 ──
        reporter_name = ""
        m = re.match(r"^(.+?)\s*\|", writer_text)
        if m:
            reporter_name = m.group(1).strip()

        today_articles.append(
            {
                "article_id": idx,
                "url": article_url,
                "title": title,
                "thumbnail_url": thumbnail_url,
                "summary": summary,
                "reporter_name": reporter_name,
                "published_at": published_at,
            }
        )

    return today_articles, should_continue


# ────────────────────────── 상세 페이지 파싱 ─────────────────────

def _parse_detail(soup: BeautifulSoup, meta: dict) -> Optional[dict]:
    """
    기사 상세 페이지에서 본문, 기자 정보, 정확한 작성일시를 파싱한다.

    - 제목   : h1 태그
    - 입력일 : div#news_util01 텍스트 ("입력 : YYYY-MM-DD HH:MM")
    - 기자명 : a[href*="search=writer&find=기자명"] URL 파라미터 find= 값
    - 기자메일: div#news_content 내 a[href^="mailto:"]
    - 본문   : div#news_content (이미지 src 절대경로 변환 포함)
    """
    # ── 제목 ──
    title = meta["title"]
    h1 = soup.find("h1")
    if h1:
        t = h1.get_text(strip=True)
        if t:
            title = t
    if title == meta["title"]:
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            title = og_title["content"].strip()

    # ── 작성일시 ──
    published_at = meta["published_at"]
    util01 = soup.find("div", id="news_util01")
    if util01:
        dt = _parse_detail_date(_text(util01))
        if dt:
            published_at = dt
    else:
        # fallback: 전체 텍스트에서 검색
        dt = _parse_detail_date(soup.get_text())
        if dt:
            published_at = dt

    # ── 기자명 ──
    reporter_name = meta.get("reporter_name", "")
    writer_link = soup.find("a", href=re.compile(r"search=writer"))
    if writer_link:
        # href="/search/list.asp?search=writer&find=원병철" → "원병철"
        href = writer_link.get("href", "")
        find_m = re.search(r"find=([^&]+)", href)
        if find_m:
            reporter_name = find_m.group(1).strip()

    # ── 기자 이메일 ──
    reporter_email = ""
    content_div = soup.find("div", id="news_content")
    if content_div:
        # div#news_content 내 첫 번째 mailto 링크 → 기자 개인 이메일
        mailto = content_div.find("a", href=re.compile(r"^mailto:", re.I))
        if mailto:
            reporter_email = mailto["href"].replace("mailto:", "").strip()

    # ── 본문 HTML / 텍스트 ──
    content_html = ""
    content_text = ""
    if content_div:
        # 이미지 src → 절대 URL 변환
        for img in content_div.find_all("img"):
            src = img.get("src", "")
            if src and not src.startswith("http"):
                img["src"] = _abs_url(src)
        content_html = str(content_div)
        content_text = content_div.get_text(separator="\n", strip=True)
    else:
        logger.warning("본문 div#news_content 를 찾지 못함: %s", meta["url"])

    return {
        "article_id": meta["article_id"],
        "url": meta["url"],
        "title": title,
        "thumbnail_url": meta.get("thumbnail_url", ""),
        "summary": meta.get("summary", ""),
        "content_html": content_html,
        "content_text": content_text,
        "reporter_name": reporter_name,
        "reporter_email": reporter_email,
        "published_at": published_at,
    }


# ──────────────────────────── DB 저장 ─────────────────────────────

def _save_article(session, data: dict) -> None:
    """기사를 DB에 저장. 이미 존재하면 업데이트."""
    existing = (
        session.query(Article)
        .filter_by(article_id=data["article_id"])
        .first()
    )
    if existing:
        logger.debug("기사 업데이트: idx=%s", data["article_id"])
        for key, val in data.items():
            if key != "article_id":
                setattr(existing, key, val)
        existing.crawled_at = datetime.now()
    else:
        logger.debug("새 기사 저장: idx=%s", data["article_id"])
        session.add(Article(**data, crawled_at=datetime.now()))


# ──────────────────────────── 메인 크롤링 ─────────────────────────

def crawl(target_date: Optional[date] = None) -> dict:
    """
    target_date 에 작성된 기사를 모두 수집해 DB에 저장한다.
    target_date 미지정 시 오늘 날짜(당일) 사용.

    Returns:
        {"articles_saved": int, "errors": int}
    """
    if target_date is None:
        target_date = date.today()

    logger.info("크롤링 시작: %s", target_date)
    init_db()

    all_metas: list[dict] = []
    page = 1

    # ── 1단계: 목록 페이지 순회 → 당일 기사 메타 수집 ──
    while True:
        logger.info("목록 페이지 %d 수집 중...", page)
        soup = _get(LIST_URL, params={"skind": SKIND, "Page": page})
        if soup is None:
            logger.error("목록 페이지 %d 요청 실패", page)
            break

        today_articles, should_continue = _parse_list_page(soup, target_date)
        all_metas.extend(today_articles)
        logger.info(
            "  → 당일 기사 %d건 발견 (누적: %d건)", len(today_articles), len(all_metas)
        )

        if not should_continue:
            logger.info("이전 날짜 기사 확인 → 목록 순회 완료")
            break

        page += 1
        time.sleep(REQUEST_DELAY)

    if not all_metas:
        logger.info("당일(%s) 기사 없음", target_date)
        return {"articles_saved": 0, "errors": 0}

    logger.info("총 %d건 기사 상세 크롤링 시작", len(all_metas))

    # ── 2단계: 각 기사 상세 페이지 수집 ──
    articles_saved = 0
    errors = 0

    with Session() as session:
        for i, meta in enumerate(all_metas, 1):
            logger.info("[%d/%d] 상세 수집: %s", i, len(all_metas), meta["url"])
            soup = _get(meta["url"])
            if soup is None:
                logger.error("  → 상세 페이지 요청 실패: %s", meta["url"])
                errors += 1
                continue

            article_data = _parse_detail(soup, meta)
            if article_data is None:
                logger.error("  → 상세 파싱 실패: %s", meta["url"])
                errors += 1
                continue

            logger.info(
                "  → 제목: %s | 기자: %s <%s>",
                article_data["title"][:40],
                article_data["reporter_name"],
                article_data["reporter_email"],
            )

            try:
                _save_article(session, article_data)
                articles_saved += 1
            except Exception as e:
                logger.error(
                    "  → DB 저장 실패: idx=%s — %s", meta["article_id"], e
                )
                session.rollback()
                errors += 1
                continue

            delay = random.uniform(DETAIL_DELAY_MIN, DETAIL_DELAY_MAX)
            logger.debug("  → 다음 요청까지 %.1f초 대기", delay)
            time.sleep(delay)

        session.commit()

    result = {"articles_saved": articles_saved, "errors": errors}
    logger.info("크롤링 완료: %s", result)
    return result
