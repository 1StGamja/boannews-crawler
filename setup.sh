#!/usr/bin/env bash
# 보안뉴스 크롤러 가상환경 설정 스크립트
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"

echo "=== 보안뉴스 크롤러 환경 설정 ==="

# Python 3.9+ 확인
if ! command -v python3 &>/dev/null; then
    echo "[ERROR] python3 가 설치되어 있지 않습니다." >&2
    exit 1
fi

PY_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PY_MAJOR=$(python3 -c "import sys; print(sys.version_info.major)")
PY_MINOR=$(python3 -c "import sys; print(sys.version_info.minor)")
echo "[INFO] Python 버전: ${PY_VERSION}"

if [ "${PY_MAJOR}" -lt 3 ] || { [ "${PY_MAJOR}" -eq 3 ] && [ "${PY_MINOR}" -lt 9 ]; }; then
    echo "[ERROR] Python 3.9 이상이 필요합니다. 현재: ${PY_VERSION}" >&2
    exit 1
fi

# 가상환경 생성
if [ ! -d "${VENV_DIR}" ]; then
    echo "[INFO] 가상환경 생성 중: ${VENV_DIR}"
    python3 -m venv "${VENV_DIR}"
else
    echo "[INFO] 기존 가상환경 사용: ${VENV_DIR}"
fi

# 패키지 설치
echo "[INFO] 패키지 설치 중..."
"${VENV_DIR}/bin/pip" install --upgrade pip --quiet
"${VENV_DIR}/bin/pip" install -r "${SCRIPT_DIR}/requirements.txt" --quiet

echo ""
echo "=== 설정 완료 ==="
echo ""
echo "사용 방법:"
echo ""
echo "  # 가상환경 활성화"
echo "  source ${VENV_DIR}/bin/activate"
echo ""
echo "  # 즉시 실행 (오늘 날짜 크롤링)"
echo "  python main.py --run-now"
echo ""
echo "  # 특정 날짜 크롤링"
echo "  python main.py --date 2026-02-18"
echo ""
echo "  # 스케줄러 데몬 시작 (매일 23:50 자동 실행)"
echo "  python main.py"
echo ""
echo "  # 가상환경 없이 직접 실행"
echo "  ${VENV_DIR}/bin/python main.py --run-now"
echo ""
echo "환경변수 설정 (선택):"
echo "  export DATABASE_URL=postgresql://user:pass@localhost/boannews  # PostgreSQL 사용 시"
