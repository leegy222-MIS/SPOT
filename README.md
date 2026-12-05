# S.P.O.T.

서울 25개 자치구에서 **어느 행정동을 먼저 현장 조사할지** 비교하는 AI개발환경의이해 B팀 프로젝트입니다. [실행 화면](https://7sohhpiiudzbfehsd7e4dz.streamlit.app/)

## 인증키 없이 시작하기

Python 3.10 이상을 준비합니다. GitHub에서 내려받거나 복제한 저장소의 최상위 폴더에서 운영체제에 맞는 명령을 실행합니다. 패키지 설치에는 인터넷이 필요합니다.

**Windows PowerShell**

```powershell
cd SPOT
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_web.py
```

**macOS·Linux**

```sh
cd SPOT
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run_web.py
```

브라우저가 자동으로 열리지 않으면 **실행한 PC에서** `http://127.0.0.1:8501`을 엽니다. 기본 실행은 API 키 없이 종로구 샘플을 사용합니다. **17개 동 · 시설 33곳 · 시설 0곳인 동 6개**가 표시되면 정상입니다.

1. **행정동 순위**에서 행을 선택하고 **선택한 동 담기**를 누릅니다. **비교할 동 고르기**에서 이름으로 바로 검색할 수도 있습니다.
2. 두 동을 담고 **후보 2곳 비교**를 눌러 점수 차이, 주요 수치, 시간대별 그래프를 확인합니다.
3. 최소 평균 생활인구를 `1000000`으로 설정해 0건 안내를 확인한 뒤 `0`으로 되돌립니다.

서울 전체를 같은 API 구성으로 실행하려면 마지막 명령에 `--data data/deploy/seoul`을 붙입니다. 서울 전체 화면의 **서울 자치구 지도**에서 자치구를 누르면 같은 화면의 순위표가 갱신됩니다.

## 인증키로 생활인구 수집

서울 열린데이터광장 키가 있으면 `SPOT/.env.example`을 같은 폴더에 `.env`로 복사한 뒤 `SEOUL_OPEN_DATA_API_KEY` 값을 채웁니다. 패키지 설치를 마친 뒤 `SPOT` 폴더에서 가상환경의 Python으로 아래 명령을 실행합니다.

```sh
python collect_population.py --start-date 2026-11-20 --output input/api-check
```

Windows에서 가상환경을 활성화하지 않았다면 `python` 자리에 `.\.venv\Scripts\python.exe`를 사용합니다. macOS·Linux에서는 `.venv/bin/python`을 사용할 수 있습니다. 수집한 생활인구와 정제된 시설 CSV로 재분석하는 전체 과정은 앱 README에 정리했습니다. [수집·전처리 안내](SPOT/README.md#인증키가-있을-때-수집하고-다시-분석하기)

[상세 README](SPOT/README.md) · [요건정의서](SPOT/docs/requirements.md) · [건수 검증표](SPOT/docs/verification.md) · [프롬프트 기록](prompts.md)
