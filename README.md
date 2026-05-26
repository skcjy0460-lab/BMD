# DXA Review Desk

골밀도(DXA) 결과의 중심골 기준값을 산출하고, 골밀도 검사 및 골다공증치료제 급여기준을 찾아볼 수 있는 Streamlit 내부 검토 도구입니다. 참고 서비스의 기능적 요구만 반영하고, 화면은 별도의 워크벤치형 레이아웃으로 설계했습니다.

## 주요 기능

- 왼쪽 패널: L1-L4 및 hip T-score 입력, 요추 배제 사유 기록, 중심골 최저 결과 산출, 규칙 기반 `AI 보조판정`
- 오른쪽 패널: 진단/추적검사 급여 적용 검토, 키워드 기반 기준 검색, 공식 원문 링크
- 의료 안전장치: 환자 식별정보 미수집, 판정의 보조적 성격 명시, 기준 시행일과 공식 근거 표시

## 설치 및 실행

현재 작업 폴더에는 검증에 사용한 가상환경이 준비되어 있으므로 아래 명령으로 바로 실행할 수 있습니다.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

다른 PC에서 새로 설치할 경우 Python 3.10 이상 환경에서 아래 순서로 준비합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## 테스트

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 수록 근거

- 건강보험심사평가원 공고 제2025-132호(약제), `골다공증 약제 사용에 있어 다334가 골밀도검사(DXA)의 결과(중심골)의 평가방법`, 2025-06-01 진료분부터
  - https://www.hira.or.kr/rc/insu/insuadtcrtr/InsuAdtCrtrPopup.do?mtgHmeDd=20250601&mtgMtrRegSno=0003&sno=2
- 보건복지부 고시 제2023-293호(행위), `다334 골밀도검사의 급여기준`, 2024-01-01 시행
  - https://www.hira.or.kr/rc/insu/insuadtcrtr/InsuAdtCrtrPopup.do?mtgHmeDd=20231229&mtgMtrRegSno=0031&sno=6
- 보건복지부 고시 제2024-72호(약제), `[일반원칙] 골다공증 치료제`, 2024-05-01 시행
  - https://www.hira.or.kr/rc/insu/insuadtcrtr/InsuAdtCrtrPopup.do?mtgHmeDd=20240501&mtgMtrRegSno=0001&sno=1

## 운영 전 유의사항

급여기준과 심사지침은 개정될 수 있습니다. 운영 배포 시에는 원문 개정 여부를 다시 확인하고, 앱의 기준 데이터와 시행일도 함께 갱신해야 합니다. 이 앱은 최종 진단, 처방 또는 청구 판단을 자동 확정하지 않습니다.
