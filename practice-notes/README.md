# 실습 기록 (AI 서비스 인 프로덕션)

이 저장소로 진행한 강의별 실습 결과 문서와 실습 중 만든 도우미 스크립트입니다.
서비스 코드가 아니어서 배포에는 포함되지 않습니다(`.gcloudignore` 에서 제외). 비밀값은 들어 있지 않습니다.

## 1202 — GitHub Actions로 자동 배포하기

| 강 | 결과 문서 | 함께 만든 것 |
| --- | --- | --- |
| 1 | [들어가며](1202/1번실습/1강_들어가며_실습결과.md) | [상태확인.ps1](1202/1번실습/상태확인.ps1), [백업 패치](1202/1번실습/백업_hello_main_slow.patch) |
| 2 | [자동 배포와 GitHub Actions 구성](1202/2번실습/2강_자동배포와_GitHub_Actions_구성_실습결과.md) | |
| 3 | [브랜치, PR과 첫 워크플로 실행](1202/3번실습/3강_브랜치_PR과_첫_워크플로_실행_실습결과.md) | [run_watch.py](1202/3번실습/run_watch.py) — `gh run watch` 대신 실행 결과 지켜보기 |
| 4 | [GitHub Actions에 배포 권한 주기 (WIF)](1202/4번실습/4강_GitHub_Actions에_배포_권한_주기_실습결과.md) | [wif_setup.ps1](1202/4번실습/wif_setup.ps1) |
| 5 | [머지하면 배포되는 워크플로](1202/5번실습/5강_머지하면_배포되는_워크플로_실습결과.md) | |
| 6 | [자동 배포에서 생기는 문제와 되돌리기](1202/6번실습/6강_자동_배포에서_생기는_문제와_되돌리기_실습결과.md) | [pr_flow.ps1](1202/6번실습/pr_flow.ps1) — 푸시 / noreply 머지 + 배포 지켜보기 |
| 7 | [추가 과제](1202/7번실습/7강_추가_과제_실습결과.md) | [audit_summary.py](1202/7번실습/audit_summary.py) — 감사 로그 요약, [wif-test-repo/](1202/7번실습/wif-test-repo/) — 과제 2 연습 저장소 사본 |

## 1203 — CI 테스트와 staging 환경 만들기

| 강 | 결과 문서 | 함께 만든 것 |
| --- | --- | --- |
| 1 | [들어가며](1203/1번실습/1강_들어가며_실습결과.md) | [상태확인.ps1](1203/1번실습/상태확인.ps1) |
| 2 | [테스트 만들고 로컬에서 돌리기](1203/2번실습/2강_테스트_만들고_로컬에서_돌리기_실습결과.md) | [tz_compare.ps1](1203/2번실습/tz_compare.ps1) — Windows에서 한국 시간 / UTC pytest 비교 |
| 3 | [PR마다 CI 테스트 돌리기](1203/3번실습/3강_PR마다_CI_테스트_돌리기_실습결과.md) | |
| 4 | [staging과 production 나누기](1203/4번실습/4강_staging과_production_나누기_실습결과.md) | [make_staging_secret.ps1](1203/4번실습/make_staging_secret.ps1) — 키를 화면·기록에 남기지 않고 시크릿 만들기 |
| 5 | [브랜치 보호](1203/5번실습/5강_브랜치_보호_실습결과.md) | |
| 6 | [CI 실패 원인 찾기와 staging 확인](1203/6번실습/6강_CI_실패_원인_찾기와_staging_확인_실습결과.md) | [staging 화면 캡처](1203/6번실습/D_버튼_사라짐_staging.png), `tests/test_air_quality.py` (E04) |
| 7 | [정리와 회고](1203/7번실습/7강_정리와_회고_실습결과.md) | 남은 빈 곳을 실제 설정에서 확인 (같은 소스, 다른 이미지 다이제스트 등) |

> 4강부터 변경은 **작업 브랜치 → PR(base `staging`) → staging 배포 확인 → staging→main PR → 배포 승인 → production** 순서로 나갑니다.

## PR 기록

| PR | 내용 | 결과 |
| --- | --- | --- |
| #1 | README에 저장소 설명 한 줄 추가 | Merged |
| #2 | 연습용 hello 워크플로 추가 | Merged |
| #3 | main 머지 시 Cloud Run 자동 배포 | Merged |
| #4 / #5 | LLM API 키 환경변수 이름 변경 / 그 Revert | 배포 실패 → Revert |
| #6 / #7 | 약속 시각 저장 형식 단순화 / 그 Revert | 17:00 버그 → Revert |
| #8 | 화면에 배포된 커밋 SHA 표시 | Merged |
| #9 | 약속 시각 테스트 추가 (E07) | Merged |
| #10 | PR마다 테스트를 돌리는 CI 추가 | Merged |
| #11 | 약속 시각 저장 형식 단순화 (CI 확인용) | CI 실패 확인 후 Closed |
| #12 | 1202·1203 실습 기록 추가 (이 폴더) | Merged |
| #13 | staging, production 환경으로 나눠 배포 (base: staging) | Merged → staging 배포 |
| #14 | staging 변경을 production 에 반영 | Merged → 승인 후 production 배포 |
| #15 | 1203 4강 실습 기록 추가 (base: staging) | Merged |
| #16 | staging 변경을 production 에 반영 (4강 실습 기록) | Merged → 승인 후 production 배포 |
| #17 | 1203 5강 실습 기록 + 1202 7강 과제 2 결과 (base: staging) | 브랜치 보호 후 첫 **웹 Merge 버튼** 머지 |
| #18 | staging 변경을 production 에 반영 (5강 실습 기록) | Merged → 승인 후 production 배포 |
| #19 / #20 / #21 | 위기 판정 / 날씨 키워드 / 약속 시간대 망가뜨린 변경 (CI 확인용) | CI 실패 → **머지 버튼 막힘** 확인 후 Closed |
| #22 / #24 | 보내기 버튼 숨김 / 그 Revert (base: staging) | CI 통과 → staging 에서 발견 → Revert. main 으로 보내지 않음 |
| #23 | E04 테스트 추가 (base: staging) | CI `13 passed` → Merged |
| #25 | 1203 6강 실습 기록 (base: staging) | Merged |
| #26 | staging 변경을 production 에 반영 (6강 실습 기록, E04 테스트) | Merged → 승인 후 production 배포 (`friend-agent-00022-fd8`) |
| #27 | 1203 7강 정리와 회고 기록 (base: staging) | Merged |

> 스크립트 안의 경로(`C:\ai-aigent\...`)는 실습한 PC 기준입니다. 다른 PC에서 쓰려면 경로를 바꿔야 합니다.
