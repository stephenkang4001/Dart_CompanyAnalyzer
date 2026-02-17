"""EBITDA 계산 모듈.

재무제표 데이터에서 영업이익, 감가상각비, 무형자산상각비를 추출하여
EBITDA를 계산합니다.

EBITDA = 영업이익 + 감가상각비 + 무형자산상각비
"""

from __future__ import annotations

from typing import Optional


def _parse_amount(value: str) -> int:
    """금액 문자열을 정수로 변환합니다.

    DART API 응답의 금액은 문자열로 오며, 음수는 앞에 '-'가 붙습니다.
    빈 문자열이나 None인 경우 0을 반환합니다.
    """
    if not value or value.strip() == "":
        return 0
    cleaned = value.replace(",", "").strip()
    if not cleaned or cleaned == "-":
        return 0
    return int(cleaned)


def _find_account(
    statements: list[dict],
    sj_div: str,
    keywords: list[str],
    amount_field: str = "thstrm_amount",
) -> tuple[int, Optional[str]]:
    """재무제표에서 특정 계정과목을 찾아 금액을 반환합니다.

    Args:
        statements: 전체 재무제표 계정과목 리스트.
        sj_div: 재무제표 구분 (IS, CIS, CF 등).
        keywords: 계정명에 포함되어야 하는 키워드 리스트 (OR 조건).
        amount_field: 금액 필드명.

    Returns:
        (금액, 계정명) 튜플. 찾지 못하면 (0, None).
    """
    for item in statements:
        if item.get("sj_div") != sj_div:
            continue
        account_nm = item.get("account_nm", "")
        for keyword in keywords:
            if keyword in account_nm:
                amount = _parse_amount(item.get(amount_field, ""))
                return amount, account_nm
    return 0, None


def _find_all_accounts(
    statements: list[dict],
    sj_div: str,
    keywords: list[str],
    amount_field: str = "thstrm_amount",
) -> list[tuple[int, str]]:
    """재무제표에서 키워드에 해당하는 모든 계정과목을 찾습니다.

    Args:
        statements: 전체 재무제표 계정과목 리스트.
        sj_div: 재무제표 구분.
        keywords: 계정명에 포함되어야 하는 키워드 리스트 (OR 조건).
        amount_field: 금액 필드명.

    Returns:
        (금액, 계정명) 튜플 리스트.
    """
    results = []
    for item in statements:
        if item.get("sj_div") != sj_div:
            continue
        account_nm = item.get("account_nm", "")
        for keyword in keywords:
            if keyword in account_nm:
                amount = _parse_amount(item.get(amount_field, ""))
                results.append((amount, account_nm))
                break
    return results


def calculate_ebitda(statements: list[dict]) -> dict:
    """재무제표 데이터에서 EBITDA를 계산합니다.

    계산 방식:
        EBITDA = 영업이익 + 감가상각비 + 무형자산상각비

    영업이익은 손익계산서(IS) 또는 포괄손익계산서(CIS)에서 추출하고,
    감가상각비와 무형자산상각비는 현금흐름표(CF)에서 추출합니다.

    Args:
        statements: DART API에서 받은 전체 재무제표 계정과목 리스트.

    Returns:
        계산 결과를 담은 dict:
            - operating_profit: 영업이익
            - operating_profit_account: 사용된 계정명
            - depreciation: 감가상각비
            - depreciation_account: 사용된 계정명
            - amortization: 무형자산상각비
            - amortization_account: 사용된 계정명
            - ebitda: 계산된 EBITDA
            - warnings: 경고 메시지 리스트
    """
    warnings = []

    # 1. 영업이익 추출 (손익계산서 IS → 포괄손익계산서 CIS 순으로 시도)
    operating_profit, op_account = _find_account(
        statements, "IS", ["영업이익", "영업손실"]
    )
    if op_account is None:
        operating_profit, op_account = _find_account(
            statements, "CIS", ["영업이익", "영업손실"]
        )
    if op_account is None:
        warnings.append(
            "영업이익 계정을 찾을 수 없습니다. 0으로 처리합니다."
        )

    # 2. 감가상각비 추출 (현금흐름표 CF)
    depreciation_keywords = [
        "감가상각비",
        "유형자산상각비",
        "감가상각",
    ]
    depreciation, dep_account = _find_account(
        statements, "CF", depreciation_keywords
    )
    if dep_account is None:
        # 현금흐름표에 없는 경우 경고
        warnings.append(
            "현금흐름표에서 감가상각비를 찾을 수 없습니다. "
            "일부 기업은 주석에만 기재합니다. 0으로 처리합니다."
        )

    # 3. 무형자산상각비 추출 (현금흐름표 CF)
    amortization_keywords = [
        "무형자산상각비",
        "무형자산상각",
    ]
    amortization, amor_account = _find_account(
        statements, "CF", amortization_keywords
    )
    if amor_account is None:
        warnings.append(
            "현금흐름표에서 무형자산상각비를 찾을 수 없습니다. 0으로 처리합니다."
        )

    # 4. 추가: 사용권자산상각비 (IFRS16 관련)
    rou_depreciation, rou_account = _find_account(
        statements, "CF", ["사용권자산상각비", "사용권자산감가상각비"]
    )
    if rou_account is not None:
        warnings.append(
            f"사용권자산상각비({rou_depreciation:,}원)가 발견되었습니다. "
            "IFRS16 적용 기업의 경우 EBITDA 해석에 주의가 필요합니다."
        )

    # EBITDA 계산
    ebitda = operating_profit + depreciation + amortization

    return {
        "operating_profit": operating_profit,
        "operating_profit_account": op_account,
        "depreciation": depreciation,
        "depreciation_account": dep_account,
        "amortization": amortization,
        "amortization_account": amor_account,
        "rou_depreciation": rou_depreciation,
        "rou_depreciation_account": rou_account,
        "ebitda": ebitda,
        "ebitda_with_rou": ebitda + rou_depreciation,
        "warnings": warnings,
    }


def format_ebitda_report(
    company_name: str,
    bsns_year: str,
    result: dict,
    fs_div: str = "CFS",
) -> str:
    """EBITDA 계산 결과를 사람이 읽을 수 있는 리포트 문자열로 변환합니다.

    Args:
        company_name: 기업명.
        bsns_year: 사업연도.
        result: calculate_ebitda()의 반환값.
        fs_div: 재무제표 구분 (CFS/OFS).

    Returns:
        포맷팅된 리포트 문자열.
    """
    fs_label = "연결재무제표" if fs_div == "CFS" else "개별재무제표"
    lines = [
        "=" * 60,
        f"  EBITDA 분석 리포트",
        "=" * 60,
        f"  기업명      : {company_name}",
        f"  사업연도    : {bsns_year}년",
        f"  재무제표    : {fs_label}",
        "-" * 60,
        "",
        "  [구성 항목]",
        "",
    ]

    # 영업이익
    op_label = result["operating_profit_account"] or "영업이익 (미발견)"
    lines.append(f"  {op_label:<30s} {result['operating_profit']:>18,} 원")

    # 감가상각비
    dep_label = result["depreciation_account"] or "감가상각비 (미발견)"
    lines.append(f"  (+) {dep_label:<26s} {result['depreciation']:>18,} 원")

    # 무형자산상각비
    amor_label = result["amortization_account"] or "무형자산상각비 (미발견)"
    lines.append(
        f"  (+) {amor_label:<26s} {result['amortization']:>18,} 원"
    )

    lines.append("")
    lines.append("-" * 60)
    lines.append(f"  EBITDA                           {result['ebitda']:>18,} 원")

    # 사용권자산상각비 포함 EBITDA
    if result.get("rou_depreciation_account"):
        rou_label = result["rou_depreciation_account"]
        lines.append("")
        lines.append(f"  참고: {rou_label:<24s} {result['rou_depreciation']:>18,} 원")
        lines.append(
            f"  EBITDA (사용권자산 포함)         {result['ebitda_with_rou']:>18,} 원"
        )

    # 경고 메시지
    if result["warnings"]:
        lines.append("")
        lines.append("-" * 60)
        lines.append("  [참고사항]")
        for w in result["warnings"]:
            lines.append(f"  * {w}")

    lines.append("")
    lines.append("=" * 60)
    return "\n".join(lines)
