# 코드 구조 문서

## 개요

Open DART API를 활용해 상장/비상장 기업의 재무제표를 조회하고 EBITDA를 계산하는 CLI 프로그램입니다.

```
EBITDA = 영업이익 + 감가상각비 + 무형자산상각비
```

---

## 파일 구성

```
EBITDA/
├── main.py              # 진입점 및 사용자 인터페이스
├── corp_loader.py       # 로컬 XML 파일에서 기업 목록 로드
├── dart_client.py       # Open DART API 통신 계층 (재무제표 조회)
├── ebitda_calculator.py # EBITDA 계산 및 리포트 포맷
├── requirements.txt     # 의존성 패키지
├── .env.example         # 환경변수 예시
├── data/
│   └── CORPCODE.xml     # DART에서 내려받은 기업 목록 XML (직접 준비 필요)
└── doc/
    └── code_structure.md
```

> `data/CORPCODE.xml`은 DART `corpCode.xml` API로 내려받은 ZIP 파일에서 추출하여 배치합니다.

---

## 모듈별 설명

### `main.py` — 진입점 및 UI

사용자 입력을 받아 흐름을 제어합니다. API 클라이언트와 계산기 모듈을 조합하며, 비즈니스 로직은 갖지 않습니다.

**주요 함수**

| 함수 | 역할 |
|---|---|
| `get_api_key()` | `.env` 또는 환경변수에서 `DART_API_KEY` 로드 |
| `get_corp_xml_path()` | `CORP_XML_PATH` 환경변수 또는 기본값(`data/CORPCODE.xml`) 반환 |
| `search_company(loader)` | 기업명 또는 6자리 종목코드로 검색 → 사용자가 목록에서 선택 |
| `select_report_type()` | 사업보고서 / 반기 / 분기 선택 → `(reprt_code, 보고서명)` 반환 |
| `select_fs_div()` | 연결(CFS) / 개별(OFS) 재무제표 선택 |
| `main()` | 위 함수들을 순서대로 호출하는 메인 루프. CFS 실패 시 OFS 자동 재시도 |

**실행 흐름**

```
main()
  └─ get_api_key()
  └─ CorpLoader.load()                  # 로컬 XML에서 기업 목록 로드
  └─ [루프]
       ├─ search_company(loader)        # 기업 선택
       ├─ 사업연도 입력
       ├─ select_report_type()
       ├─ select_fs_div()
       ├─ DartClient.get_full_financial_statements()
       ├─ calculate_ebitda()
       └─ format_ebitda_report() → 출력
```

---

### `corp_loader.py` — 기업 목록 로더

로컬 `CORPCODE.xml` 파일을 읽어 기업 목록을 제공합니다. DART API 호출 없이 동작합니다.

**`CorpLoader` 클래스**

```python
CorpLoader(xml_path: str)
```

| 메서드 | 반환 | 설명 |
|---|---|---|
| `load()` | `List[Dict]` | XML 파일을 읽어 기업 목록 반환. 결과를 내부 캐싱 |
| `find_by_name(company_name)` | `List[Dict]` | 기업명 부분 일치 검색 |
| `find_by_stock_code(stock_code)` | `Optional[Dict]` | 6자리 종목코드로 단일 기업 검색 |

**지원 XML 형식 (DART 원본)**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<result>
  <list>
    <corp_code>00126380</corp_code>
    <corp_name>삼성전자</corp_name>
    <stock_code>005930</stock_code>
    <modify_date>20231231</modify_date>
  </list>
</result>
```

**CORPCODE.xml 준비 방법**

1. [Open DART](https://opendart.fss.or.kr) → 개발 가이드 → 공시정보 → 고유번호
2. `GET https://opendart.fss.or.kr/api/corpCode.xml?crtfc_key=YOUR_KEY` 호출
3. 응답 ZIP 파일 내 `CORPCODE.xml` 추출 → `EBITDA/data/CORPCODE.xml`에 저장

---

### `dart_client.py` — DART API 클라이언트

DART API와의 HTTP 통신을 담당합니다. 재무제표 조회만 처리하며, 기업 목록 조회는 `corp_loader.py`가 담당합니다. 외부 의존성: `requests`.

**`DartClient` 클래스**

```python
DartClient(api_key: str)
```

| 메서드 | 반환 | 설명 |
|---|---|---|
| `_get(endpoint, params)` | `dict` | JSON 응답 API 공통 호출 내부 메서드 |
| `get_full_financial_statements(corp_code, bsns_year, reprt_code, fs_div)` | `List[Dict]` | `fnlttSinglAcntAll` 엔드포인트로 전체 재무제표 조회 |
| `get_company_info(corp_code)` | `dict` | `company` 엔드포인트로 기업개황 조회 |

---

### `ebitda_calculator.py` — 계산 및 리포트

재무제표 리스트를 받아 EBITDA를 계산하고 결과를 포맷합니다. 외부 의존성 없음.

**내부 헬퍼 함수**

| 함수 | 설명 |
|---|---|
| `_parse_amount(value)` | DART 금액 문자열(`"1,234,567"`, `"-"`, `""`)을 `int`로 변환 |
| `_find_account(statements, sj_div, keywords, amount_field)` | 재무제표 구분(`sj_div`)과 키워드로 첫 번째 매칭 계정 반환 |
| `_find_all_accounts(statements, sj_div, keywords, amount_field)` | 매칭되는 모든 계정 반환 |

**`calculate_ebitda(statements)` → `dict`**

재무제표 계정과목 리스트를 입력받아 구성 항목을 추출합니다.

| 항목 | 출처 | 키워드 |
|---|---|---|
| 영업이익 | IS (없으면 CIS) | `영업이익`, `영업손실` |
| 감가상각비 | CF | `감가상각비`, `유형자산상각비`, `감가상각` |
| 무형자산상각비 | CF | `무형자산상각비`, `무형자산상각` |
| 사용권자산상각비 | CF | `사용권자산상각비`, `사용권자산감가상각비` |

> `sj_div` 코드: `IS`=손익계산서, `CIS`=포괄손익계산서, `CF`=현금흐름표

반환 `dict` 키:

```python
{
    "operating_profit": int,           # 영업이익
    "operating_profit_account": str,   # 실제 사용된 계정명
    "depreciation": int,               # 감가상각비
    "depreciation_account": str,
    "amortization": int,               # 무형자산상각비
    "amortization_account": str,
    "rou_depreciation": int,           # 사용권자산상각비 (IFRS16)
    "rou_depreciation_account": str,
    "ebitda": int,                     # 영업이익 + 감가상각비 + 무형자산상각비
    "ebitda_with_rou": int,            # EBITDA + 사용권자산상각비
    "warnings": List[str],             # 계정 미발견 등 주의 메시지
}
```

**`format_ebitda_report(company_name, bsns_year, result, fs_div)` → `str`**

`calculate_ebitda()` 결과를 터미널 출력용 문자열로 변환합니다.
사용권자산상각비가 있는 경우 IFRS16 참고 항목을 추가로 표시합니다.

---

## 의존성

| 패키지 | 용도 |
|---|---|
| `requests` | HTTP API 호출 |
| `python-dotenv` | `.env` 파일 로드 |
| `xmltodict` | XML → dict 변환 (기업 코드 파싱) |
| `tabulate` | 기업 검색 결과 테이블 출력 |

---

## 환경변수

| 변수 | 필수 | 기본값 | 설명 |
|---|---|---|---|
| `DART_API_KEY` | 필수 | - | [Open DART](https://opendart.fss.or.kr) 에서 발급받은 API 인증키 |
| `CORP_XML_PATH` | 선택 | `data/CORPCODE.xml` | 기업 목록 XML 파일 경로 |

`.env` 파일 또는 `export` 명령으로 설정합니다.

---

## DART API 엔드포인트 참고

| 엔드포인트 | 설명 |
|---|---|
| `GET /corpCode.xml` | 전체 기업 고유번호 (ZIP+XML) — 직접 사용 안 함, 파일 준비용 |
| `GET /fnlttSinglAcntAll.json` | 단일회사 전체 재무제표 |
| `GET /company.json` | 기업개황 |

보고서 코드: `11011`=사업보고서, `11012`=반기, `11013`=1분기, `11014`=3분기
