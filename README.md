# S.P.O.T.

서울 25개 자치구에서 **어느 행정동을 먼저 현장 조사할지** 비교하는 AI개발환경의이해 B팀 프로젝트입니다. [실행 화면](https://7sohhpiiudzbfehsd7e4dz.streamlit.app/)

## 교차 실행 빠른 시작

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

1. **후보 탐색**에서 순위표의 왼쪽을 눌러 동의 상세 수치를 확인합니다.
2. 두 동을 **후보 비교**에 담아 점수 차이와 시간대별 그래프가 나오는지 확인합니다.
3. 최소 평균 생활인구를 `1000000`으로 설정해 0건 안내를 확인한 뒤 `0`으로 되돌립니다.

서울 전체를 같은 API 구성으로 실행하려면 마지막 명령에 `--data data/deploy/seoul`을 붙입니다. Streamlit 공유 화면의 **서울 지도**에서 자치구를 클릭하면 조회 지역을 바꿀 수 있습니다.

[자세한 실행 및 데이터 설명](SPOT/README.md) · [요건정의서](SPOT/docs/requirements.md) · [건수 검증표](SPOT/docs/verification.md)
