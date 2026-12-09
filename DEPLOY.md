# 배포

- 저장소: `jesusbonkor/Bogey-practice` (public)
- 라이브: https://jesusbonkor.github.io/Bogey-practice/
- 방식: GitHub Pages, `main` 브랜치 루트. `.nojekyll` 포함(정적 파일 그대로 서빙).

## 처음 배포

```bash
gh repo create jesusbonkor/Bogey-practice --public \
  --description "보기 대령 행진곡 · 금관 6중주 파트 연습 (파트별 합주/솔로/마이너스원, 총보 6쪽)"
git init -b main && git add -A && git commit -m "보기 대령 행진곡 금관 6중주 파트 연습 앱"
git remote add origin https://github.com/jesusbonkor/Bogey-practice.git
git push -u origin main
gh api -X POST repos/jesusbonkor/Bogey-practice/pages \
  -f 'source[branch]=main' -f 'source[path]=/'
```

## 갱신

```bash
git add -A && git commit -m "..." && git push
```

빌드가 끝나면 `curl -s -o /dev/null -w "%{http_code}" https://jesusbonkor.github.io/Bogey-practice/` 로 200 확인.

## 검수(테스트)

```bash
python3 test-app.py      # 레이아웃·기능·하단 조작부·모바일 모드
python3 test-music.py    # 음악 진행·도돌이·일시정지/정지·메트로놈
```

두 스크립트는 8813/8814 포트로 로컬 서버를 띄워 헤드리스 크로미움으로 확인한다.
이 작업 환경의 크로미움은 런타임 라이브러리(nspr·nss·atk·X 라이브러리 등)가 빠져 있어,
`/workspace/.libs/root/usr/lib/x86_64-linux-gnu` 에 데비안 패키지를 풀어 두고 두 스크립트가
시작할 때 `LD_LIBRARY_PATH` 에 자동으로 넣는다(없으면 건너뜀). 다시 받아야 하면 같은 방식으로
`deb.debian.org/debian/pool/main/...` 에서 deb 을 받아 `dpkg-deb -x` 로 풀면 된다.
