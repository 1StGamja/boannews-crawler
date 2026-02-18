"""
SQLAlchemy ORM models for 보안뉴스 크롤러.

DB 구조 (확인일: 2026-02-18)
- articles: 기사 목록
  - article_id : 보안뉴스 기사 고유 ID (URL 의 idx 파라미터)
  - url         : 기사 상세 URL
  - title       : 기사 제목
  - thumbnail_url : 썸네일 이미지 URL
  - summary     : 목록 페이지 기사 요약 (내용 일부)
  - content_html: 기사 본문 HTML (이미지 포함)
  - content_text: 기사 본문 순수 텍스트
  - reporter_name : 기자명
  - reporter_email: 기자 이메일
  - published_at : 기사 작성일시 (KST)
  - crawled_at  : 크롤링 일시
"""

import os
from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, DateTime, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# 환경변수 DATABASE_URL 미설정 시 SQLite 기본값 사용
# PostgreSQL-14 전환 시: DATABASE_URL=postgresql://user:pass@host/dbname
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///app.db")

engine = create_engine(DATABASE_URL, echo=False)
Session = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    article_id = Column(
        String(50), unique=True, nullable=False,
        comment="보안뉴스 기사 고유 ID (URL idx 파라미터)"
    )
    url = Column(String(500), nullable=False, comment="기사 상세 URL")
    title = Column(String(1000), nullable=False, comment="기사 제목")
    thumbnail_url = Column(String(500), nullable=True, comment="썸네일 이미지 URL")
    summary = Column(Text, nullable=True, comment="목록 페이지 기사 내용 요약")
    content_html = Column(Text, nullable=True, comment="기사 본문 HTML (이미지 src 포함)")
    content_text = Column(Text, nullable=True, comment="기사 본문 순수 텍스트")
    reporter_name = Column(String(100), nullable=True, comment="기자명")
    reporter_email = Column(String(200), nullable=True, comment="기자 이메일")
    published_at = Column(DateTime, nullable=False, comment="기사 작성일시 (KST)")
    crawled_at = Column(
        DateTime, default=datetime.now, onupdate=datetime.now,
        comment="크롤링 일시"
    )

    def __repr__(self) -> str:
        return f"<Article id={self.article_id} title={self.title[:40]!r}>"


def init_db() -> None:
    """DB 테이블 초기화 (없으면 생성)."""
    Base.metadata.create_all(engine)
