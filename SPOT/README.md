
# S.P.O.T.

AI개발환경의이해 기말 프로젝트 B팀. 서울에서 스터디카페 입지를 검토하는 예비 창업자가 **어느 행정동을 먼저 현장 조사할지** 비교할 수 있는 웹 서비스입니다. 자치구, 조회 기간·시각, 최소 인구를 선택하면 API 서버가 행정동별 10~29세 내국인 생활인구 평균과 정제한 독서실·스터디카페 수를 계산합니다. Streamlit 화면에서 결과를 표와 그래프로 볼 수 있습니다.

## 키 없이 웹 시연하기

Python 3.10 이상을 준비하고 이 폴더에서 아래 명령을 실행합니다. 첫 설치에는 인터넷이 필요합니다. 마지막 명령은 조회 API와 화면을 함께 시작합니다. 노트북에서 브라우저가 자동으로 열리지 않으면 터미널에 표시된 화면 주소로 접속합니다. 기본 화면 포트는 8501이고 API 포트는 8765입니다. 종료할 때는 터미널에서 Ctrl+C를 누릅니다.

Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_web.py
```

macOS·Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run_web.py
```

Python이 3.10보다 낮거나 패키지가 설치되지 않았다면 `run_web.py`가 원인과 해결 방법을 안내하고 종료합니다.

기본 실행은 API 키와 전체 원본 없이 **`data/sample/jongno/`의 실제 종로구 샘플**을 읽습니다.

1. 첫 화면에 종로구 **17개 동**, 시설 **33곳**, 시설 0곳인 동 **6개**와 지도·순위표가 표시됩니다.
2. 화면 상단에서 조회 기간이나 시각을 선택하고 **조건 적용**을 누르면 결과가 바뀝니다. 서울 전체 데이터로 실행하면 서울 전체 또는 자치구를 선택할 수 있습니다.
3. **최소 평균 생활인구**를 `1000000`으로 설정하면 결과 0개 안내가 표시됩니다. `0`으로 되돌려 **조건 적용**을 누르면 결과가 다시 표시됩니다.
4. **행정동 순위**에서 행을 선택하면 유효 관측 행과 비식별 제외 건수가 나타납니다. **선택한 동 담기** 또는 **비교할 동 고르기** 검색으로 두 동을 고르고 **후보 2곳 비교**를 누릅니다. 행을 선택하면 왼쪽 지도에 그 동의 위치가 📍 핀과 동 이름으로 표시됩니다.
5. 조건 영역의 **요일**에서 전체·평일·주말을, **시간대 묶음**에서 심야·오전·오후·저녁을 고를 수 있습니다. 묶음을 고르고 **조건 적용**을 누르면 관측 시각 슬라이더도 그 시간대로 바뀝니다. 조회 기간(2026-10-24~11-20)은 평일 20일, 주말 8일입니다.
6. 순위표 아래 **스터디카페·독서실이 없는 동** 펼침 메뉴에서 해당 업소가 0곳인 동을 평균 생활인구 순으로 볼 수 있습니다. 스카 수요점수와 순위는 계산하지 않습니다.
7. **현재 결과 CSV 내려받기**는 지금 적용한 조건의 순위표를 저장합니다. **데이터 출처와 기준일**에서는 두 자료의 시점 차이와 숫자 처리 기준을 확인할 수 있습니다.
8. 두 동을 비교하면 평균 생활인구와 스터디카페·독서실 수에서 어느 동이 앞서는지, 스카 수요점수는 어느 쪽이 높은지 표시합니다. **시간대별 생활인구** 그래프는 선택한 기간의 00~23시 평균을 비교합니다. 상단 시각 필터는 순위표와 스카 수요점수에 적용됩니다.
9. 서울 전체 자료를 사용하면 **서울 자치구 지도**에서 자치구를 누르면 옆 순위표가 갱신됩니다. 모바일에서는 순위표가 지도 아래에 표시됩니다. 지도 아래의 **서울 전체 보기**로 돌아갑니다. 상단의 자치구 선택도 계속 사용할 수 있습니다.

## 팀에 비공개 사이트로 보여주기

`app_cloud.py`는 저장소의 `data/deploy/seoul/`에 있는 정리된 CSV로 서울 25개 자치구를 조회합니다. 기본 화면에는 서울 전체 **427개 동, 시설 2,589곳, 시설 0곳인 동 35개**가 표시됩니다. 상단의 **자치구**를 바꾸거나 지도를 누르면 그 자치구에 속한 동과 시설을 비교할 수 있습니다. 웹 링크는 Streamlit Community Cloud가 제공하고, 팀원은 초대받은 계정으로 로그인해 화면을 볼 수 있습니다.

1. GitHub **Private** 저장소에 프로젝트 코드, `SPOT/data/deploy/seoul/` 및 키 없는 로컬 실행용 `SPOT/data/sample/`을 둡니다. 인증키가 든 `.env`와 출처에서 받은 원본은 PC에 보관합니다.
2. Streamlit Community Cloud에 GitHub로 로그인한 뒤 **Create app → Yup, I have an app**을 선택합니다. 비공개 저장소에 접근할 수 있도록 권한을 연결합니다.
3. 저장소와 배포 브랜치를 선택하고 **Main file path에 `SPOT/app_cloud.py`**를 입력합니다. 배포 화면은 저장소의 CSV를 읽으므로 Secrets의 입력란은 비워둡니다. 이미 배포 중인 앱은 연결된 브랜치에 변경을 합치면 같은 주소에 반영됩니다. [배포 방법](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
4. **App settings → Sharing**에서 **Only specific people can view this app**을 확인합니다. 앱의 **Share**에서 팀원 이메일을 입력해 **Invite**하면 브라우저로 여는 링크가 전달됩니다. 화면만 보여줄 때는 앱 보기 권한을 사용합니다. [비공개 앱 공유 방법](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)

배포용 화면을 PC에서 시험하려면 저장소 최상위에서 가상환경의 Python으로 `python -m streamlit run SPOT/app_cloud.py`를 실행합니다. 수업 시연에서 FastAPI와 화면의 연동은 `SPOT` 폴더의 `run_web.py`로 재현합니다.

## 데이터와 계산 기준

생활인구는 **2026년 10월 24일\~11월 20일, 매일 00\~23시** 서울시 Open API로 수집한 팀의 저장본입니다. 경쟁시설은 **2026년 9월 30일 기준** 서울 상가 배포 CSV에서 정제한 자료입니다. 결과는 9월 말 시설 현황과 그 이후의 생활인구를 결합한 것입니다. 출처: 서울특별시·KT, 서울시 통신데이터. [행정동별 서울 생활인구(250m)](https://data.seoul.go.kr/dataList/OA-23016/S/1/datasetView.do), [소상공인시장진흥공단 상가(상권)정보 파일데이터](https://www.data.go.kr/data/15083033/fileData.do)

- **생활인구**는 행정동·일자·시각마다 남녀 각각의 10\~14세, 15\~19세, 20\~24세, 25\~29세 값 8개를 합산합니다. 하나라도 비식별값 `*`이면 해당 관측행을 평균의 합계와 분모에서 제외합니다. 선택한 기간·시각의 유효 관측에 같은 가중치를 적용합니다. 숫자 관측이 하나도 없는 동의 평균과 점수는 빈칸으로 표시합니다.
- **시설 수**는 최종 시설 목록을 고유 상가업소번호 기준으로 다시 집계해 전체 동별 집계표와 대조했습니다. 0곳은 배포본에서 정제한 뒤 그 동에 집계된 대상 시설이 0곳이라는 뜻입니다.
- **결합**은 행정동 코드의 공백을 제거하고 8자리 문자열로 맞춘 뒤 수행합니다. 서울시 기준의 8자리 코드 또는 끝에 `00`이 붙은 10자리 행정동 코드를 읽을 수 있습니다. [서울 생활인구 행정동 코드 안내](https://data.seoul.go.kr/dataVisual/seoul/seoulLivingPopulation.do)
- **순위**는 **스카 수요점수(생활인구 ÷ 시설 수)** = `10~29세 평균 생활인구 ÷ 스터디카페·독서실 수`의 큰 값 순입니다. '스카'는 스터디카페·독서실, '시설 수'는 그 동의 스터디카페·독서실(곳)입니다. 생활인구는 실제 이용자 수가 아닌 추정치이므로 이 값은 이용자 수가 아니라 현장 조사 순서를 정하는 참고 지표입니다. 선택한 조건의 행정동 안에서 반올림 전 값으로 내림차순 정렬하고, 동점은 행정동 코드 오름차순으로 처리했습니다. 스터디카페·독서실이 0곳인 동은 나눌 수 없어 순위에서 제외하고 별도 목록으로 보여 줍니다.
- **샘플 범위**는 서울 전체 427개 동 중 종로구 17개 동의 28일 관측과 이 동들에 속하는 시설 집계 전부입니다. 조회한 동의 범위에 따라 서울 전체 조회의 순위와 달라질 수 있습니다. [건수 검증표](docs/verification.md)
- **지도 경계**는 통계청 통계지리정보서비스(SGIS)에서 공공누리 제1유형으로 공개한 행정동 경계를 바탕으로 만든 `vuski/admdongkor`의 2026년 10월 1일 자료를 사용했습니다. 서울 지역 경계를 25개 자치구로 병합·단순화하고, 지도 라벨 좌표를 추가했습니다. 가공된 경계 데이터는 CC BY 4.0입니다. [통계청 SGIS](https://sgis.kostat.go.kr), [지도 원본](https://github.com/vuski/admdongkor/blob/078ef4ac13b8bfeb215d2eabace49f4fdea71d5e/ver20261001/HangJeongDong_ver20261001.geojson), [출처 및 이용조건](https://github.com/vuski/admdongkor/blob/078ef4ac13b8bfeb215d2eabace49f4fdea71d5e/LICENSE-DATA), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## 발견한 버그와 해결 과정

### 순위 공식이 건수 검증표와 달랐던 문제 
- **증상:** 시설이 0곳인 잠실3동이 1위를 하는 등 0곳 동이 순위 상위권에 있었고, 이화동 18시 점수가 검증표의 5,375.84가 아니라 4,031.88로 나왔습니다.
- **원인 확인:** 표의 숫자를 직접 나눠 보니 한강로동은 13,624.72 ÷ 1인데 점수가 6,812.36이었습니다. `analysis.py`가 '평균 ÷ (시설 수 + 1)'로 계산하고 있었습니다.
- **수정:** 시설이 0곳이면 점수를 비우고(None) 나머지는 '평균 ÷ 시설 수'로 계산하도록 고쳤습니다. 기존 정렬 코드가 점수 없는 동을 맨 뒤로 보내고 순위를 비우게 되어 있어, 시설 있는 392개 동만 순위가 매겨집니다.
- **검증:** 배포 앱에서 종로구 18시가 청운효자동 5,455.86 → 이화동 5,375.84 → 사직동 4,847.46으로, 서울 전체 이화동이 12시 15위 → 18시 9위로 나와 건수 검증표와 같은 것을 확인했습니다.

## 서울 전체 데이터와 조회 API

`SPOT` 폴더에서 `python run_web.py --data data/deploy/seoul`을 실행하면 서울 전체에 대해 FastAPI와 화면을 함께 시연할 수 있습니다. 팀의 로컬 데이터가 `data/full/`에 있으면 `--data data/full`도 사용할 수 있습니다.

### 인증키가 있을 때 수집하고 다시 분석하기

1. `SPOT`에서 `.env.example`을 `.env`로 복사합니다. `SEOUL_OPEN_DATA_API_KEY=` 오른쪽에 서울 열린데이터광장에서 발급받은 키를 넣습니다. `.env`는 Git에서 제외합니다.
2. 가상환경의 Python으로 하루를 수집합니다. 시험 수집 디렉터리는 팀 원본과 구분됩니다. 서비스명은 `Spop250mLocalResdDong`이며, 조회 가능 범위는 서울시의 최근 자료 제공 기간을 따릅니다. [서울시 Open API 명세](https://data.seoul.go.kr/dataList/OA-23016/A/1/datasetView.do)

```sh
python collect_population.py --start-date 2026-11-20 --output input/api-check
```

   `--end-date`를 추가하면 종료일까지 하루씩 수집합니다. 같은 날짜의 파일이 있으면 재사용합니다. CLI의 Python은 Windows의 `.\.venv\Scripts\python.exe` 또는 macOS·Linux의 `.venv/bin/python`으로 바꿔 실행할 수 있습니다.

3. 팀 생활인구 원본 `seoul_population_YYYYMMDD_raw.csv`를 `input/raw/`에 모으고, 팀의 최종 시설 목록과 전체 동별 집계표를 `input/`에 둡니다. 팀의 기존 분석 기간을 재현할 때는 28일 저장본을 사용합니다. 공개 API에서 같은 기간을 새로 받을 수 있다면 다음 명령으로 `input/raw/`에 저장할 수 있습니다.

```sh
python collect_population.py --start-date 2026-10-24 --end-date 2026-11-20 --output input/raw
```

4. 시설 CSV와 결합한 뒤 앱을 실행합니다. 새 기간을 분석할 때에는 시설 자료와의 기준 시점 차이를 기록합니다.

```sh
python prepare_data.py --raw-dir input/raw --facility-counts input/04b_행정동별_시설수_전체동.csv --facility-list input/03_최종_시설목록.csv --output data/full
python run_web.py --data data/full
```

수집 코드는 문서의 API 형식과 팀 원본 열을 바탕으로 추가했습니다. 페이지 분할, 응답 건수, 중복 행과 비식별 표시는 모의 응답으로 확인했습니다. 팀의 실제 수집 건수는 [수집 보고서](docs/collection_report.csv)에서 볼 수 있습니다. `prepare_data.py`는 동별 시설 건수를 재계산하고 `areas.csv`, `population.csv`, `verification.json`을 만듭니다.

주소 끝에 `/docs`를 붙인 API 서버 문서에서 다음 요청을 시험할 수 있습니다.

| 요청 | 동작 |
| --- | --- |
| `GET /api/options` | 선택 가능한 자치구와 날짜 범위 |
| `GET /api/compare?start_date=2026-10-24&end_date=2026-11-20` | 조회 범위의 통계와 순위(응답 필드 `score`가 스카 수요점수). `district`, `start_hour`, `end_hour`, `min_population`을 추가해 필터링 |
| `GET /api/hourly?start_date=2026-10-24&end_date=2026-11-20&dong_code=11110515&dong_code=11110530` | 한 곳 또는 두 곳의 행정동 코드로 요청한 기간의 00~23시 평균 생활인구와 유효·제외 관측 건수 |
| (공통 옵션) `day_type=all\|weekday\|weekend` | `compare`, `hourly`, `hourly_ranks`에 추가해 전체·평일(월~금)·주말(토·일)만 집계합니다. 기본은 `all`이고 다른 값은 HTTP 422 |
| `GET /api/hourly_ranks?start_date=2026-10-24&end_date=2026-11-20&dong_code=11110640&dong_code=11110530` | 한 곳 또는 두 곳의 00~23시 순위 변화. `district`를 주면 그 자치구 안에서 순위를 매기며, 시설이 1곳 이상인 동끼리 비교 |
| 예외 응답 | 범위 밖 조건은 HTTP 400 또는 422. 맞는 동이 없으면 HTTP 200과 `{"count":0,"rows":[]}` |

### 지도 핀 좌표(dong_points.csv)

지도의 📍 핀은 `data/deploy/seoul/dong_points.csv`(서울 427개 동)와 `data/sample/jongno/dong_points.csv`(종로구 17개 동)의 좌표를 씁니다. 파일이 없거나 좌표가 없는 동은 핀만 생략되고 나머지 기능은 그대로 동작합니다. 좌표는 지도 경계와 같은 자료(`vuski/admdongkor` 2026-10-01판)에서 **동 모양 안쪽에 있는 대표점**을 뽑은 값이며, 동 코드는 경계 파일 `adm_cd2`의 앞 8자리와 맞춰 결합했습니다. 다시 만들려면 경계 파일을 받은 뒤 아래를 실행합니다. 좌표를 만들 때만 `shapely`가 필요하고, 앱 실행에는 필요 없어서 `requirements.txt`에는 넣지 않았습니다.

```sh
pip install shapely
python prepare_dong_points.py --boundaries HangJeongDong_ver20261001.geojson \
    --areas data/deploy/seoul/areas.csv --output data/deploy/seoul/dong_points.csv
```

### 테스트 실행

`SPOT` 폴더에서 `python -m unittest discover tests`를 실행하면 서울 전체 배포 데이터로 손계산 예시(이화동 18시: 16,127.52 ÷ 3 = 5,375.84, 9위)와 427·392·35개 동 집계를 자동으로 확인합니다. 후보 비교 화면의 **점수 계산 과정**과 **시간대별 순위 변화**는 같은 계산을 사용합니다.

처음 만든 가상 데이터 CLI도 `python spot.py sample`로 실행할 수 있습니다. [요건정의서와 완료 기준](docs/requirements.md) · [프롬프트 기록](../prompts.md)
