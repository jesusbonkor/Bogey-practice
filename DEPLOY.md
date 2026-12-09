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

## 홍보·공유 이미지

| 파일 | 쓰임 | 만드는 곳 |
| --- | --- | --- |
| `og-promo.png` (1200×630) | 카톡·문자 링크 미리보기 (`index.html` 의 `og:image`) | `promo/og.html` + `promo/build_og.py` |
| `downloads/bogey-practice-kakao-promo.png` (1080×1080) | 카톡방에 직접 올리는 정사각 홍보 이미지 | `promo/poster.html` + `promo/build_promo.py` |

두 빌드 모두 `promo/promo-bg-square.png` 삽화와 `PretendardVariable.ttf` 를 그대로 넣어(HTML 안에
base64 로 심음) 헤드리스 크로미움으로 찍는다. 그래서 아래 검수용 라이브러리 경로가 필요하다.

```bash
cd promo && LD_LIBRARY_PATH=/workspace/.chromium-libs/root/usr/lib/x86_64-linux-gnu \
  python3 build_og.py && python3 build_promo.py
```

카톡은 한 번 긁어 간 미리보기를 캐시에 오래 들고 있으므로, 이미지를 바꾼 뒤에는
<https://developers.kakao.com/tool/clear/og> 에서 `https://jesusbonkor.github.io/Bogey-practice/`
를 지워 주고 다시 붙여 넣어야 새 그림이 뜬다.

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
