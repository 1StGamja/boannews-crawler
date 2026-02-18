"""
보안뉴스 취약점 경고 및 보안 업데이트 크롤러 실행 진입점.

사용법:
  python main.py                     # 스케줄러 데몬 시작 (매일 23:50 자동 실행)
  python main.py --run-now           # 즉시 오늘 날짜 크롤링 실행
  python main.py --date 2026-02-18   # 특정 날짜 크롤링 실행
"""

import argparse
import logging
import signal
import sys
import time
from datetime import date, datetime

import schedule

from crawler import crawl

# ──────────────────────────── 로깅 설정 ───────────────────────────

LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("crawler.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("main")


# ──────────────────────────── 스케줄 작업 ────────────────────────

def scheduled_job() -> None:
    logger.info("=" * 60)
    logger.info("스케줄 실행 시작: %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    logger.info("=" * 60)
    try:
        result = crawl()
        logger.info(
            "완료 — 기사 %d건 저장, 오류 %d건",
            result["articles_saved"],
            result["errors"],
        )
    except Exception as e:
        logger.exception("크롤링 중 예외 발생: %s", e)


def run_scheduler() -> None:
    """매일 23:50 에 크롤링 스케줄을 등록하고 데몬 루프를 실행."""
    schedule.every().day.at("23:50").do(scheduled_job)
    logger.info("스케줄러 시작: 매일 23:50 실행 예정")
    logger.info("종료하려면 Ctrl+C 를 누르세요.")

    def _handle_signal(sig, frame):
        logger.info("종료 신호 수신 (%s). 스케줄러 종료.", sig)
        sys.exit(0)

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    while True:
        schedule.run_pending()
        time.sleep(30)


# ──────────────────────────── CLI ─────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="보안뉴스 취약점 경고 및 보안 업데이트 크롤러",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--run-now",
        action="store_true",
        help="스케줄 없이 지금 즉시 오늘 날짜 크롤링 실행",
    )
    parser.add_argument(
        "--date",
        type=str,
        metavar="YYYY-MM-DD",
        help="특정 날짜의 기사 크롤링 (예: 2026-02-18)",
    )
    args = parser.parse_args()

    if args.date:
        try:
            target = datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError:
            logger.error(
                "날짜 형식 오류: %s (YYYY-MM-DD 형식이어야 합니다)", args.date
            )
            sys.exit(1)
        logger.info("지정 날짜 크롤링 시작: %s", target)
        result = crawl(target)
        logger.info(
            "완료 — 기사 %d건 저장, 오류 %d건",
            result["articles_saved"],
            result["errors"],
        )
    elif args.run_now:
        logger.info("즉시 실행 (오늘: %s)", date.today())
        result = crawl()
        logger.info(
            "완료 — 기사 %d건 저장, 오류 %d건",
            result["articles_saved"],
            result["errors"],
        )
    else:
        run_scheduler()


if __name__ == "__main__":
    main()
