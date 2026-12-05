"""Start the local S.P.O.T. API and Streamlit interface."""

import argparse
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
MIN_PYTHON = (3, 10)
REQUIRED_PACKAGES = ("fastapi", "uvicorn", "streamlit", "pandas", "altair", "dotenv")


def check_environment():
    """실행 전에 Python 버전과 패키지 설치 여부를 확인해 알아보기 쉬운 안내를 낸다."""
    if sys.version_info < MIN_PYTHON:
        found = ".".join(map(str, sys.version_info[:3]))
        raise ValueError(
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} 이상이 필요합니다. 지금 Python은 {found}입니다. "
            "더 높은 버전으로 가상환경을 만든 뒤 다시 실행해 주세요. 예: python3.11 -m venv .venv"
        )
    missing = [name for name in REQUIRED_PACKAGES if importlib.util.find_spec(name) is None]
    if missing:
        raise ValueError(
            f"패키지가 설치되지 않았습니다({', '.join(missing)}). "
            "가상환경의 Python으로 `-m pip install -r requirements.txt`를 먼저 실행해 주세요."
        )


def check_port(port):
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise ValueError(f"포트 {port}를 사용 중입니다. 다른 포트를 지정해 주세요.")


def wait_for_api(process, url):
    deadline = monotonic() + 20
    while process.poll() is None and monotonic() < deadline:
        try:
            with urlopen(url + "/api/options", timeout=2):
                return
        except HTTPError as error:
            if error.code == 503:
                raise ValueError("API 서버가 데이터 파일을 읽을 수 없습니다.") from error
        except (URLError, TimeoutError):
            pass
        sleep(0.25)
    raise ValueError("API 서버가 시작되지 않았습니다. 터미널의 오류 메시지를 확인해 주세요.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="정리된 데이터 폴더. 예: data/full")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--api-port", type=int, default=8765)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    if args.port == args.api_port or any(not 1 <= port <= 65535 for port in (args.port, args.api_port)):
        parser.error("화면과 API에 각각 다른 올바른 포트 번호를 지정해 주세요.")

    env = os.environ.copy()
    api_url = f"http://127.0.0.1:{args.api_port}"
    env["SPOT_API_URL"] = api_url
    if args.data:
        env["SPOT_DATA_DIR"] = str(args.data.resolve())
    api = None
    try:
        check_environment()
        check_port(args.port)
        check_port(args.api_port)
        api = subprocess.Popen([
            sys.executable, "-m", "uvicorn", "api:app", "--port", str(args.api_port),
        ], cwd=ROOT, env=env)
        wait_for_api(api, api_url)
        config = Path(".streamlit/config.toml")
        streamlit_dir = ROOT
        if not (ROOT / config).is_file() and (ROOT.parent / config).is_file():
            streamlit_dir = ROOT.parent
        command = [
            sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.port", str(args.port), "--server.address", "127.0.0.1",
        ]
        if args.headless:
            command.append("--server.headless=true")
        return subprocess.call(command, cwd=streamlit_dir, env=env)
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError) as error:
        print(f"실행 오류: {error}", file=sys.stderr)
        return 1
    finally:
        if api is not None and api.poll() is None:
            api.terminate()
            try:
                api.wait(timeout=5)
            except subprocess.TimeoutExpired:
                api.kill()
                api.wait()


if __name__ == "__main__":
    sys.exit(main())
