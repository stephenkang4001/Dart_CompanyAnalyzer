"""Open DART API 클라이언트 모듈.

금융감독원 전자공시시스템(DART) Open API를 통해
재무제표 데이터를 가져오는 기능을 제공합니다.

기업 고유번호 조회는 corp_loader.py를 사용하세요.
Updated : KSW
"""

from typing import Dict, List

import requests


BASE_URL = "https://opendart.fss.or.kr/api"

DART_ERROR_MESSAGES = {
    "010": "등록되지 않은 인증키입니다. API 키를 확인하세요.",
    "011": "사용할 수 없는 인증키입니다. 활성화 여부를 확인하세요.",
    "012": "접근할 수 없는 IP입니다.",
    "020": "요청 제한을 초과했습니다. 잠시 후 다시 시도하세요.",
    "100": "필드의 부적절한 값입니다.",
    "800": "시스템 점검 중입니다.",
    "900": "정의되지 않은 오류입니다.",
}


class DartClient:
    """Open DART API 클라이언트."""

    def __init__(self, api_key: str):
        self.api_key = api_key

    def _get(self, endpoint: str, params: dict) -> dict:
        """DART API에 GET 요청을 보내고 JSON 응답을 반환합니다."""
        params["crtfc_key"] = self.api_key
        url = f"{BASE_URL}/{endpoint}.json"
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def get_full_financial_statements(
        self,
        corp_code: str,
        bsns_year: str,
        reprt_code: str = "11011",
        fs_div: str = "CFS",
    ) -> List[Dict]:
        """단일회사 전체 재무제표를 조회합니다.

        Args:
            corp_code: 기업 고유번호 (8자리).
            bsns_year: 사업연도 (예: '2023').
            reprt_code: 보고서 코드.
                - '11013': 1분기보고서
                - '11012': 반기보고서
                - '11014': 3분기보고서
                - '11011': 사업보고서 (기본값)
            fs_div: 재무제표 구분.
                - 'CFS': 연결재무제표 (기본값)
                - 'OFS': 개별재무제표

        Returns:
            재무제표 계정과목 리스트.
        """
        params = {
            "corp_code": corp_code,
            "bsns_year": bsns_year,
            "reprt_code": reprt_code,
            "fs_div": fs_div,
        }
        data = self._get("fnlttSinglAcntAll", params)

        if data.get("status") != "000":
            msg = data.get("message", "알 수 없는 오류")
            raise ValueError(
                f"DART API 오류 (status={data.get('status')}): {msg}"
            )

        return data.get("list", [])

    def get_company_info(self, corp_code: str) -> dict:
        """기업개황을 조회합니다.

        Args:
            corp_code: 기업 고유번호 (8자리).

        Returns:
            기업개황 정보 dict.
        """
        params = {"corp_code": corp_code}
        data = self._get("company", params)

        if data.get("status") != "000":
            msg = data.get("message", "알 수 없는 오류")
            raise ValueError(
                f"DART API 오류 (status={data.get('status')}): {msg}"
            )

        return data
