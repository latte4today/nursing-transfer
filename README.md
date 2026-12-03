# 전국 간호학과 일반편입 정보

2026년 12월 2일 기준의 검증 진행본입니다. 입시 지원에 필요한 최종 일정과 자격은 대학 입학처의 해당 학년도 모집요강에서 확인합니다.

- 브라우저에서 `site/index.html`을 열어 대학 검색, 복합 필터, 학교 다중 선택, 관심 대학 비교를 사용할 수 있습니다.
- `site/data/roster-audit.json`에 한국간호교육평가원 공식 목록의 225개 프로그램과 초기 후보 간 대조 결과가 있습니다.
- `site/data/audit.json`은 학교별 공식 모집인원, 공지 감시 설정, 공개 성적 및 교표의 검증 현황입니다.
- `reviewed.json`과 `reviewed_results.json`은 학교 공식 문서에서 직접 확인한 기록입니다. 새 확정 수치 입력 후 `python scripts/update.py --offline`과 `python scripts/audit.py`를 실행합니다.
- 기존 미확인 수치는 자료 보존용 필드에 남아 있으며 모집인원, 합계, 비교 및 그래프에서 제외됩니다.
- 이전 모집인원·지원인원·경쟁률 변경 기록과 공개 성적 변경 기록은 각 학교의 이력에 남습니다.

## 운영 구성

Cloudflare Pages에서 `site`를 정적 사이트로 배포하며 저장소 루트의 `functions`는 Cloudflare Workers 런타임에서 실행합니다. `schema.sql`을 프로젝트 전용 D1에 적용하고 `DB`로 바인딩합니다. Pages Functions 환경의 `SITE_URL`, `MAIL_FROM`과 비밀 값 `RESEND_API_KEY`, `INGEST_SECRET`, `INVITE_CODE`를 구성합니다. Resend 발신 설정에는 운영자가 소유한 발신 도메인 인증이 필요할 수 있습니다.

GitHub Actions의 `SITE_URL` 변수와 `INGEST_SECRET` 비밀 값은 빠른 감시에 사용됩니다. 간격 목표는 15분입니다. 상세 자료 수집은 6시간 주기로 동작하고 검토 후보와 오류를 기록합니다. Cloudflare Git 연동 또는 명시적 Pages 배포 워크플로로 프런트엔드를 갱신합니다. 이메일 주소와 비밀 값은 공개 저장소 및 정적 파일에 입력하지 않습니다.

## 검증

`node --test`는 SQLite 기반 D1 모의 어댑터와 Resend 모의 응답을 사용합니다. 실제 운영 상태는 전국 대학 데이터 검증 보고서를 확인합니다.

## 간호학과 일정과 위치

- 호남대·아주대·전주대의 공식 HTML 일정은 `scripts/refresh_schedules.py`가 15분 간격 설정으로 확인합니다. 정정 공지 또는 원문이 모호하거나 열람에 실패하면 직전 확인값이 유지됩니다. 기존 일정의 변경 이력은 카탈로그에 남습니다.
- 지도는 출처가 있는 간호학과 소재 캠퍼스만 표시합니다. 핀은 캠퍼스 인근의 대략적인 위치입니다.
