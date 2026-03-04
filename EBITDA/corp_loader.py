"""기업 고유번호 로더 모듈.

DART에서 내려받은 CORPCODE.xml 파일을 읽어 기업 목록을 반환합니다.

XML 파일 형식 (DART 원본):
    <?xml version="1.0" encoding="UTF-8"?>
    <result>
      <list>
        <corp_code>00126380</corp_code>
        <corp_name>삼성전자</corp_name>
        <stock_code>005930</stock_code>
        <modify_date>20231231</modify_date>
      </list>
      ...
    </result>

CORPCODE.xml 파일 준비 방법:
    1. https://opendart.fss.or.kr → 개발 가이드 → 공시정보 → 고유번호
    2. corpCode.xml API 호출로 ZIP 다운로드
    3. ZIP 파일 내 CORPCODE.xml 파일을 추출하여 원하는 경로에 저장

사용 예:
    from corp_loader import CorpLoader

    loader = CorpLoader("data/CORPCODE.xml")
    results = loader.find_by_name("삼성")
    corp = loader.find_by_stock_code("005930")
"""

from typing import Dict, List, Optional

import xmltodict


class CorpLoader:
    """로컬 CORPCODE.xml 파일에서 기업 목록을 로드합니다."""

    def __init__(self, xml_path: str):
        """
        Args:
            xml_path: CORPCODE.xml 파일 경로.
        """
        self.xml_path = xml_path
        self._corp_codes: Optional[List[Dict]] = None

    def load(self) -> List[Dict]:
        """XML 파일을 읽어 기업 목록을 반환합니다.

        Returns:
            각 기업의 corp_code, corp_name, stock_code, modify_date를 담은 dict 리스트.

        Raises:
            FileNotFoundError: XML 파일이 존재하지 않을 때.
            ValueError: XML 파싱에 실패했을 때.
        """
        if self._corp_codes is not None:
            return self._corp_codes

        try:
            with open(self.xml_path, encoding="utf-8") as f:
                raw = f.read()
        except FileNotFoundError:
            raise FileNotFoundError(
                f"기업 목록 XML 파일을 찾을 수 없습니다: {self.xml_path}\n"
                "DART(https://opendart.fss.or.kr)에서 corpCode.xml API를 호출하여\n"
                "ZIP 파일을 내려받은 후 CORPCODE.xml을 해당 경로에 저장하세요."
            )

        try:
            parsed = xmltodict.parse(raw)
        except Exception as e:
            raise ValueError(f"XML 파싱 실패: {e}")

        corp_list = parsed.get("result", {}).get("list")
        if not corp_list:
            raise ValueError(
                f"XML 파일에서 기업 목록을 찾을 수 없습니다: {self.xml_path}\n"
                "파일 형식이 DART CORPCODE.xml 형식인지 확인하세요."
            )

        if isinstance(corp_list, dict):
            corp_list = [corp_list]

        self._corp_codes = corp_list
        return self._corp_codes

    def find_by_name(self, company_name: str) -> List[Dict]:
        """기업명으로 부분 일치 검색합니다.

        Args:
            company_name: 검색할 기업명 (부분 일치).

        Returns:
            일치하는 기업 정보 리스트.
        """
        corp_list = self.load()
        search_term = company_name.strip()
        return [
            corp for corp in corp_list
            if search_term in corp.get("corp_name", "")
        ]

    def find_by_stock_code(self, stock_code: str) -> Optional[Dict]:
        """6자리 종목코드로 단일 기업을 검색합니다.

        Args:
            stock_code: 6자리 종목코드 (예: '005930').

        Returns:
            일치하는 기업 정보 dict 또는 None.
        """
        corp_list = self.load()
        for corp in corp_list:
            sc = corp.get("stock_code")
            if sc and sc.strip() == stock_code:
                return corp
        return None
