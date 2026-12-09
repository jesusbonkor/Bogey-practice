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
