# Grading Dashboard

## 설치 및 실행 (WSL2 Ubuntu)

```bash
cd /home/kilroy/prj/grading
uv init --name grading --no-workspace   # 최초 프로젝트 초기화 시 한 번
uv venv grading                         # 별도 이름의 가상환경(필요 시)
uv add streamlit pandas openpyxl
uv add --dev pytest
```

일반 실행은 uv가 관리하는 프로젝트 기본 `.venv`를 사용합니다. 별도로 만든 `grading/` 환경을 선택해 실행하려면 `uv run --python grading/bin/python ...`을 사용합니다.

원본 파일은 `/home/kilroy/prj/grading/data/scr.csv`에 둡니다. CSV는 UTF-8/UTF-8-SIG를 지원하고, Excel 입력은 `.xlsx` 또는 `.xls` 확장자와 `DATA_PATH` 설정으로 읽을 수 있습니다. 첫 행의 컬럼명은 `sid,name,dept,mid,fin,absent,hw`여야 합니다. 입력 파일이 없으면 앱이 DB와 테이블을 생성하고 안내를 표시합니다.

```bash
uv run pytest -q
uv run streamlit run app.py --server.address 0.0.0.0
```

실행 후 브라우저에서 `http://localhost:8501`을 엽니다. WSL2의 포트 전달이 동작하지 않으면 Ubuntu 터미널에 표시된 Network URL을 확인하세요.

DB는 프로젝트 루트의 `stat2030.db`, 테이블은 `grades`입니다. 재실행할 때마다 CSV가 있으면 성적을 다시 계산해 테이블을 갱신합니다.

터미널에서 DB 스키마와 성적 내용을 확인할 수 있습니다.

```bash
cd /home/kilroy/prj/grading
sqlite3 stat2030.db '.schema grades'
sqlite3 -header -column stat2030.db 'SELECT sid, name, mid, fin, att, hw, total, rank, grade FROM grades ORDER BY rank, sid;'
```

`sqlite3` 명령이 없다면 Ubuntu에서 `sudo apt install sqlite3`로 설치할 수 있습니다.

등급은 학급 인원에서 각 누적 상한의 내림 정수석을 사용합니다(A 최대 30%, A+B 최대 70%, A+B+C 최대 95%). 점수가 같은 학생은 학번 오름차순으로 등급 자리를 배정하고, 순위는 공동순위(`method=min`)로 계산합니다. 출석 0점 또는 과제 0점인 학생은 항상 F이며, 이 학생들은 A/B/C 정원 배정 대상에서 제외합니다. 따라서 강제 F 비율 때문에 A/B/C가 상한보다 적을 수 있습니다.

## 데이터 처리 및 검증

- 실제 성적 파일(`data/scr.csv`)은 개인정보라서 저장소에 올리지 않습니다. `.gitignore`가 `data/`와 `*.db`를 제외합니다.
- 이번 실습에서는 실제 성적 파일을 받지 않았습니다.
- 그래서 가상의 학생 20명 데이터로 앱을 확인했습니다.
  - 등급 분포: A 6명, B 8명, C 4명, F 2명
  - 결석 7회(출석 0점)인 학생과 과제 0점인 학생은 모두 F
  - `uv run pytest -q` 테스트 통과
- 실제 데이터로 실행하려면 `sid,name,dept,mid,fin,absent,hw` 헤더가 있는 파일을 `data/scr.csv`에 두고 `stat2030.db`를 지운 뒤 앱을 실행합니다.
