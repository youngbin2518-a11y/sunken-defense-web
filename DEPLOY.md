# 배포 절차 (GitHub → Render 무료) — 개인 물량막기

> **2026-12-18 배포 완료**: https://sunken-defense.onrender.com (Render Free, Blueprint `sunken-defense`, service id `srv-dci7db2vcj2c73ekcnv0`, GitHub https://github.com/youngbin2518-a11y/sunken-defense-web)
> 공개 Git 저장소 연결(자동 배포 없음) → 수정 후에는 Render 대시보드에서 **Manual Deploy → Deploy latest commit**.
> `gh` 토큰은 push 권한이 없어, 이전과 같이 **브라우저 GitHub 웹 upload** 로 변경 파일을 올리고 Render 대시보드에서 수동 배포합니다.

이 저장소는 이미 로컬에서 `git commit` 까지 끝나 있습니다. 아래 두 가지만 하면 라이브 URL이 생깁니다.

## 1) GitHub 공개 저장소 만들기

GitHub 웹(로그인: `youngbin2518-a11y`) → **New repository**

- Repository name: `sunken-defense-web`
- Public
- README/.gitignore/gitignore 템플릿 추가 **하지 않음** (빈 저장소여야 push가 깔끔합니다)

만든 뒤 이 폴더에서:

```bash
cd sunken-defense-web
git remote add origin https://github.com/youngbin2518-a11y/sunken-defense-web.git
git branch -M main
git push -u origin main
```

> `gh` 토큰은 저장소 생성 권한이 없어서, 저장소 **생성만** 웹에서 하면 push는 git 자격증명으로 그대로 됩니다.

## 2) Render 무료 웹 서비스 만들기

`https://dashboard.render.com` (이미 로그인된 세션) → **New + → Web Service** → 위 저장소 연결

| 항목 | 값 |
| --- | --- |
| Name | `sunken-defense` (URL: `https://sunken-defense.onrender.com`) |
| Region | Singapore (한국에서 가장 가까움) |
| Branch | `main` |
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn -w 1 --threads 32 --timeout 120 -b 0.0.0.0:$PORT app:app` |
| Instance Type | **Free** |
| Health Check Path | `/healthz` |
| Auto-Deploy | Yes |

또는 저장소의 `render.yaml` 로 **Blueprint** 배포해도 같은 설정이 됩니다.

## 3) 배포 후 확인

1. `https://sunken-defense.onrender.com/healthz` → `ok`
2. 접속 → 닉네임/종족/색상 → **게임 입장** → **준비 완료** → 5초 카운트다운 → 시작
3. 성큰 건설 → 웨이브 1 몬스터 격퇴 확인
4. 친구에게 같은 링크 전달 → 2~4인 동시 플레이 확인

무료 플랜은 15분 미사용 시 슬립 → 첫 접속 30~60초 소요. 단일 프로세스 인메모리 상태이므로
**인스턴스는 1개만** 사용하세요(무료 플랜 기본값).
