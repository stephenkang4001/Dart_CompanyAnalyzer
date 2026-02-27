"""Open DART API 클라이언트 모듈.

금융감독원 전자공시시스템(DART) Open API를 통해
기업 고유번호 조회, 재무제표 데이터를 가져오는 기능을 제공합니다.
Updated : KSW
"""

import io
import json
import zipfile
from typing import Dict, List, Optional

import requests
import xmltodict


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
        self._corp_codes = None

    def _get(self, endpoint: str, params: dict) -> dict:
        """DART API에 GET 요청을 보내고 JSON 응답을 반환합니다."""
        params["crtfc_key"] = self.api_key
        url = f"{BASE_URL}/{endpoint}.json"
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def load_corp_codes(self) -> List[Dict]:
        """전체 기업 고유번호 목록을 다운로드합니다.

        Returns:
            각 기업의 corp_code, corp_name, stock_code, modify_date를 담은 dict 리스트.
        """
        if self._corp_codes is not None:
            return self._corp_codes

        url = f"{BASE_URL}/corpCode.xml"
        params = {"crtfc_key": self.api_key}
        resp = requests.get(url, params=params, timeout=60)
        resp.raise_for_status()

        # API 오류 시 ZIP 대신 JSON/XML 에러 응답이 올 수 있음
        content_type = resp.headers.get("Content-Type", "")
        if "application/json" in content_type or not zipfile.is_zipfile(
            io.BytesIO(resp.content)
        ):
            try:
                error_data = resp.json()
            except (json.JSONDecodeError, ValueError):
                try:
                    error_data = xmltodict.parse(resp.text).get("result", {})
                except Exception:
                    raise ValueError(
                        "DART API에서 예상치 못한 응답을 받았습니다. "
                        "API 키를 확인하세요."
                    )
            status = error_data.get("status", "unknown")
            message = error_data.get("message", "")
            hint = DART_ERROR_MESSAGES.get(status, "")
            raise ValueError(
                "DART API 오류 (status={status}): {message}"
                "{hint_part}".format(
                    status=status,
                    message=message,
                    hint_part=("\n  -> " + hint) if hint else "",
                )
            )

        zfile = zipfile.ZipFile(io.BytesIO(resp.content))
        xml_data = zfile.read("CORPCODE.xml").decode("utf-8")
        parsed = xmltodict.parse(xml_data)

        corp_list = parsed["result"]["list"]
        self._corp_codes = corp_list
        return self._corp_codes

    def find_corp_code(self, company_name: str) -> List[Dict]:
        """기업명으로 고유번호를 검색합니다.

        Args:
            company_name: 검색할 기업명 (부분 일치 검색).

        Returns:
            일치하는 기업 정보 리스트. 각 항목은 corp_code, corp_name, stock_code를 포함합니다.
        """
        corp_list = self.load_corp_codes()
        results = []
        search_term = company_name.strip()
        for corp in corp_list:
            if search_term in corp.get("corp_name", ""):
                results.append(corp)
        return results

    def find_corp_code_by_stock_code(self, stock_code: str) -> Optional[Dict]:
        """종목코드(6자리)로 고유번호를 검색합니다.

        Args:
            stock_code: 6자리 종목코드 (예: '005930').

        Returns:
            일치하는 기업 정보 dict 또는 None.
        """
        corp_list = self.load_corp_codes()
        for corp in corp_list:
            sc = corp.get("stock_code")
            if sc and sc.strip() == stock_code:
                return corp
        return None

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
