#!/usr/bin/env python3
"""Open DART API를 활용한 기업 EBITDA 계산 프로그램.

사용법:
    python main.py

환경변수:
    DART_API_KEY:  Open DART API 인증키 (필수)
                   https://opendart.fss.or.kr 에서 발급 가능
    CORP_XML_PATH: 기업 목록 XML 파일 경로 (기본값: data/CORPCODE.xml)
                   DART corpCode.xml API에서 내려받은 ZIP의 CORPCODE.xml을 사용

EBITDA = 영업이익 + 감가상각비 + 무형자산상각비
"""

import os
import sys
from typing import Tuple

from dotenv import load_dotenv
from tabulate import tabulate

from corp_loader import CorpLoader
from dart_client import DartClient
from ebitda_calculator import calculate_ebitda, format_ebitda_report


REPRT_CODE_MAP = {
    "1": ("11011", "사업보고서"),
    "2": ("11012", "반기보고서"),
    "3": ("11013", "1분기보고서"),
    "4": ("11014", "3분기보고서"),
}

DEFAULT_CORP_XML_PATH = "data/CORPCODE.xml"


def get_api_key() -> str:
    """환경변수에서 DART API 키를 가져옵니다."""
    load_dotenv()
    api_key = os.environ.get("DART_API_KEY", "").strip()
    if not api_key:
        print("오류: DART_API_KEY 환경변수가 설정되지 않았습니다.")
        print()
        print("다음 방법 중 하나로 API 키를 설정하세요:")
        print("  1. .env 파일에 DART_API_KEY=your_key 추가")
        print("  2. export DART_API_KEY=your_key 실행")
        print()
        print("API 키는 https://opendart.fss.or.kr 에서 발급받을 수 있습니다.")
        sys.exit(1)
    return api_key


def get_corp_xml_path() -> str:
    """환경변수 또는 기본값에서 기업 XML 파일 경로를 가져옵니다."""
    return os.environ.get("CORP_XML_PATH", "").strip() or DEFAULT_CORP_XML_PATH


def search_company(loader: CorpLoader) -> dict:
    """기업을 검색하고 사용자가 선택한 기업 정보를 반환합니다."""
    while True:
        query = input("\n기업명 또는 종목코드(6자리)를 입력하세요: ").strip()
        if not query:
            continue

        # 종목코드 입력 여부 판별 (숫자 6자리)
        if query.isdigit() and len(query) == 6:
            print(f"\n종목코드 '{query}'로 검색 중...")
            corp = loader.find_by_stock_code(query)
            if corp:
                print(f"  -> {corp['corp_name']} (고유번호: {corp['corp_code']})")
                return corp
            else:
                print(f"  종목코드 '{query}'에 해당하는 기업을 찾을 수 없습니다.")
                continue

        print(f"\n'{query}' 검색 중...")
        results = loader.find_by_name(query)

        if not results:
            print("  검색 결과가 없습니다. 다시 시도하세요.")
            continue

        # 상장사 우선 정렬 (stock_code가 있는 기업)
        results.sort(
            key=lambda x: (
                not bool(x.get("stock_code") and x["stock_code"].strip()),
                x.get("corp_name", ""),
            )
        )

        # 최대 20개까지 표시
        display = results[:20]
        table_data = []
        for i, corp in enumerate(display, 1):
            stock = (corp.get("stock_code") or "").strip()
            stock_display = stock if stock else "-"
            table_data.append([i, corp["corp_name"], corp["corp_code"], stock_display])

        print(f"\n검색 결과 ({len(results)}건, 최대 20건 표시):")
        print(
            tabulate(
                table_data,
                headers=["번호", "기업명", "고유번호", "종목코드"],
                tablefmt="simple",
            )
        )

        if len(results) > 20:
            print(f"  ... 외 {len(results) - 20}건 (검색어를 더 구체적으로 입력하세요)")

        while True:
            choice = input("\n선택할 번호를 입력하세요 (0: 다시 검색): ").strip()
            if choice == "0":
                break
            if choice.isdigit() and 1 <= int(choice) <= len(display):
                return display[int(choice) - 1]
            print("  올바른 번호를 입력하세요.")


def select_report_type() -> Tuple[str, str]:
    """보고서 종류를 선택합니다."""
    print("\n보고서 종류를 선택하세요:")
    print("  1. 사업보고서 (연간)")
    print("  2. 반기보고서")
    print("  3. 1분기보고서")
    print("  4. 3분기보고서")

    while True:
        choice = input("선택 (기본값: 1): ").strip() or "1"
        if choice in REPRT_CODE_MAP:
            return REPRT_CODE_MAP[choice]
        print("  1~4 사이의 숫자를 입력하세요.")


def select_fs_div() -> str:
    """재무제표 구분을 선택합니다."""
    print("\n재무제표 구분을 선택하세요:")
    print("  1. 연결재무제표 (CFS)")
    print("  2. 개별재무제표 (OFS)")

    while True:
        choice = input("선택 (기본값: 1): ").strip() or "1"
        if choice == "1":
            return "CFS"
        if choice == "2":
            return "OFS"
        print("  1 또는 2를 입력하세요.")


def main():
    """메인 실행 함수."""
    print("=" * 60)
    print("  Open DART 기업 EBITDA 계산기")
    print("  (EBITDA = 영업이익 + 감가상각비 + 무형자산상각비)")
    print("=" * 60)

    api_key = get_api_key()
    xml_path = get_corp_xml_path()

    print(f"\n기업 목록 파일 로드 중... ({xml_path})")
    try:
        loader = CorpLoader(xml_path)
        corp_list = loader.load()
        print(f"  완료! ({len(corp_list):,}개 기업)")
    except Exception as e:
        print(f"오류: 기업 목록 로드 실패 - {e}")
        sys.exit(1)

    client = DartClient(api_key)

    while True:
        # 1. 기업 선택
        corp = search_company(loader)
        corp_code = corp["corp_code"]
        corp_name = corp["corp_name"]

        # 2. 사업연도 입력
        bsns_year = input("\n사업연도를 입력하세요 (예: 2023): ").strip()
        if not bsns_year.isdigit() or len(bsns_year) != 4:
            print("  올바른 연도(4자리)를 입력하세요.")
            continue

        # 3. 보고서 종류 선택
        reprt_code, reprt_name = select_report_type()

        # 4. 재무제표 구분 선택
        fs_div = select_fs_div()

        # 5. 재무제표 조회
        fs_label = "연결재무제표" if fs_div == "CFS" else "개별재무제표"
        print(
            f"\n{corp_name}의 {bsns_year}년 {reprt_name} "
            f"({fs_label}) 조회 중..."
        )

        try:
            statements = client.get_full_financial_statements(
                corp_code=corp_code,
                bsns_year=bsns_year,
                reprt_code=reprt_code,
                fs_div=fs_div,
            )
        except ValueError as e:
            print(f"\n오류: {e}")
            # 연결재무제표 실패 시 개별재무제표 자동 시도
            if fs_div == "CFS":
                print("연결재무제표가 없을 수 있습니다. 개별재무제표로 재시도합니다...")
                try:
                    fs_div = "OFS"
                    statements = client.get_full_financial_statements(
                        corp_code=corp_code,
                        bsns_year=bsns_year,
                        reprt_code=reprt_code,
                        fs_div=fs_div,
                    )
                except ValueError as e2:
                    print(f"오류: {e2}")
                    continue
            else:
                continue
        except Exception as e:
            print(f"\n오류: 재무제표 조회 실패 - {e}")
            continue

        if not statements:
            print("  재무제표 데이터가 없습니다.")
            continue

        print(f"  {len(statements)}개의 계정과목을 조회했습니다.")

        # 6. EBITDA 계산
        result = calculate_ebitda(statements)

        # 7. 결과 출력
        report = format_ebitda_report(corp_name, bsns_year, result, fs_div)
        print()
        print(report)

        # 계속 여부
        again = input("\n다른 기업을 조회하시겠습니까? (y/n, 기본값: y): ").strip().lower()
        if again == "n":
            break

    print("\n프로그램을 종료합니다.")


if __name__ == "__main__":
    main()
