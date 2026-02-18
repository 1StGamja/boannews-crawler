# boannews-crawler

보안뉴스 **취약점 경고 및 보안 업데이트** 게시판의 당일 기사를 크롤링해 SQLite DB에 저장하는 프로그램.

- 대상 URL: https://www.boannews.com/media/s_list.asp?skind=5
- 수집 항목: 기사 제목, 썸네일, 본문(이미지 포함), 기자명, 기자 이메일, 작성일시

## 요구사항

- Python 3.9 이상

## 설치

```bash
cd boannews-crawler
bash setup.sh
```

## 사용법

```bash
# 가상환경 활성화
source .venv/bin/activate

# 오늘 날짜 기사 즉시 크롤링
python main.py --run-now

# 특정 날짜 기사 크롤링
python main.py --date 2026-02-18

# 스케줄러 데몬 시작 (매일 23:50 자동 실행)
python main.py
```

## 환경변수

| 변수명 | 설명 | 기본값 |
|--------|------|--------|
| `DATABASE_URL` | DB 연결 문자열 | `sqlite:///app.db` |

PostgreSQL-14 전환 시:
```bash
export DATABASE_URL=postgresql://user:pass@localhost/boannews
python main.py --run-now
```

## DB 스키마

`articles` 테이블:

| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | INTEGER | PK (자동증가) |
| article_id | VARCHAR(50) | 보안뉴스 기사 고유 ID (URL idx 파라미터) |
| url | VARCHAR(500) | 기사 상세 URL |
| title | VARCHAR(1000) | 기사 제목 |
| thumbnail_url | VARCHAR(500) | 썸네일 이미지 URL |
| summary | TEXT | 목록 페이지 기사 요약 |
| content_html | TEXT | 기사 본문 HTML (이미지 src 절대경로 변환) |
| content_text | TEXT | 기사 본문 순수 텍스트 |
| reporter_name | VARCHAR(100) | 기자명 |
| reporter_email | VARCHAR(200) | 기자 이메일 |
| published_at | DATETIME | 기사 작성일시 (KST) |
| crawled_at | DATETIME | 크롤링 일시 |

## 파일 구조

```
boannews-crawler/
├── main.py          # 실행 진입점 (CLI + 스케줄러)
├── crawler.py       # 크롤링 및 파싱 로직
├── models.py        # SQLAlchemy ORM 모델
├── requirements.txt # 의존 패키지
├── setup.sh         # 가상환경 설정 스크립트
├── .gitignore
└── README.md
```

## cron 설정 예시

```cron
50 23 * * * /data/dev/works-utils/boannews-crawler/.venv/bin/python /data/dev/works-utils/boannews-crawler/main.py --run-now >> /data/dev/works-utils/boannews-crawler/cron.log 2>&1
```
