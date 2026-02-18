#!/usr/bin/env bash
# 보안뉴스 크롤러 실행 스크립트
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="${SCRIPT_DIR}/.venv/bin/python"

# ─── 가상환경 확인 ───────────────────────────────────────────────
if [ ! -f "${VENV_PYTHON}" ]; then
    echo "[ERROR] 가상환경이 없습니다. 먼저 setup.sh 를 실행하세요."
    echo "        bash ${SCRIPT_DIR}/setup.sh"
    exit 1
fi

# ─── 사용법 출력 ─────────────────────────────────────────────────
usage() {
    cat <<EOF
사용법: $(basename "$0") <명령>

명령:
  now               오늘 날짜 기사 즉시 크롤링
  date <YYYY-MM-DD> 특정 날짜 기사 크롤링
  schedule          스케줄러 데몬 시작 (매일 23:50 자동 실행)
  help              이 도움말 출력

예시:
  $(basename "$0") now
  $(basename "$0") date 2026-02-18
  $(basename "$0") schedule
EOF
}

# ─── 명령 처리 ──────────────────────────────────────────────────
CMD="${1:-help}"

case "${CMD}" in
    now)
        echo "[INFO] 오늘 날짜 크롤링 시작..."
        cd "${SCRIPT_DIR}"
        "${VENV_PYTHON}" main.py --run-now
        ;;
    date)
        if [ -z "${2:-}" ]; then
            echo "[ERROR] 날짜를 입력하세요. 예: $(basename "$0") date 2026-02-18" >&2
            exit 1
        fi
        echo "[INFO] ${2} 크롤링 시작..."
        cd "${SCRIPT_DIR}"
        "${VENV_PYTHON}" main.py --date "${2}"
        ;;
    schedule)
        echo "[INFO] 스케줄러 데몬 시작 (매일 23:50 실행, 종료: Ctrl+C)"
        cd "${SCRIPT_DIR}"
        "${VENV_PYTHON}" main.py
        ;;
    help|--help|-h)
        usage
        ;;
    *)
        echo "[ERROR] 알 수 없는 명령: ${CMD}" >&2
        echo ""
        usage
        exit 1
        ;;
esac
