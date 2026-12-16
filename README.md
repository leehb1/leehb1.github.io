# onestar 포트폴리오

GitHub Pages 사이트와 LinkedIn용 문구가 하나의 활동 목록에서 생성됩니다. 사이트는 [leehb1.github.io](https://leehb1.github.io/)에서 배포하도록 설정했습니다.

## 처음 배포하기

1. [GitHub의 포트폴리오 저장소](https://github.com/leehb1/leehb1.github.io)를 엽니다. 무료 GitHub Pages를 사용하려면 저장소 공개 범위를 `Public`으로, 기본 브랜치를 `main`으로 설정합니다.
2. 이 폴더의 파일과 숨김 폴더 `.github`를 저장소 루트의 `main` 브랜치에 커밋합니다. 브라우저에서 업로드한다면 `.github/workflows/portfolio.yml`이 같은 경로에 생성됐는지 확인합니다.
3. 저장소 **Settings → Pages → Build and deployment → Source**에서 **GitHub Actions**를 선택합니다.
4. **Actions → Update portfolio → Run workflow**에서 `main`을 선택해 한 번 실행합니다. 배포가 성공하면 Pages 주소에서 웹사이트를 열 수 있습니다.

[GitHub Pages 공식 설정 안내](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## 새 활동을 추가하기

- **GitHub 프로젝트**는 내 공개 저장소의 **About → Topics**에 `portfolio`를 추가합니다. 포크, 보관 처리된 저장소, 포트폴리오 사이트 저장소는 수집 대상에서 제외됩니다.
- **수업, 대회, 자격증 등**은 `data/activities.json` 배열에 아래 형식으로 항목 하나를 추가해 커밋합니다. `id`는 각 활동마다 다르게 입력하고, `url`은 공개할 HTTPS 주소가 있을 때만 넣습니다.
- **이름, 소개, 관심 분야, LinkedIn 주소**는 `data/profile.json`에서 수정합니다. `linkedin`에 공개 프로필 주소를 넣으면 사이트에 링크가 표시됩니다. `githubPagesRepository`는 배포할 저장소 이름입니다.

```json
{
  "id": "my-next-activity",
  "title": "활동 제목",
  "category": "학습",
  "date": "2026-12-01",
  "summary": "무엇을 했고 어떤 결과를 얻었는지 한두 문장으로 작성합니다.",
  "tags": ["발표"]
}
```

기록이 없는 섹션은 숨깁니다. 항목이 많아지면 홈에는 일부만 표시하고, 나머지는 ‘기록 더 보기’에서 유형과 연도별로 확인할 수 있습니다. `category`에는 `프로젝트`, `수상`, `학력`, `자격증`, `학습`, `교육`, `대회`, `기타` 중 하나를 입력합니다. 학습·교육·대회·기타 항목은 활동 섹션에 표시됩니다. 날짜를 공개하지 않는 항목은 `date`를 생략할 수 있습니다. 공개 저장소나 글은 `siteLinks`에 `label`과 HTTPS `url`로 추가합니다. `siteLinks`는 사이트에만 표시됩니다. LinkedIn 게시글 초안에는 최신 활동이 최대 8개 나옵니다.

## 자동 갱신, GitHub 프로필과 LinkedIn

`main`에 커밋하면 갱신이 시작됩니다. 다른 공개 저장소의 변경은 매일 오전 9시 23분(한국 시간)에 확인하도록 예약했습니다. GitHub Actions 상황에 따라 실행 시간이 달라질 수 있습니다. 즉시 반영이 필요하면 **Update portfolio → Run workflow**를 실행합니다.

[GitHub 프로필](https://github.com/leehb1)은 이 사이트와 LinkedIn으로 연결됩니다. 프로필의 본문은 사이트와 별도로 관리합니다.

LinkedIn에서는 `linkedin-copy.txt`의 헤드라인과 소개 문구를 프로필에 붙여 넣을 수 있습니다. **프로필 섹션 추가 → 추천 → 프로젝트 → 미디어 추가 → 링크 추가**에서 Pages 주소를 연결하면, 프로필에 저장한 링크를 통해 항상 최신 사이트에 접근할 수 있습니다. 최신 게시글 초안은 각 성공한 Actions 실행의 **Artifacts → linkedin-copy**에서 받을 수 있습니다. LinkedIn 게시글은 직접 올립니다.

[LinkedIn 프로젝트 섹션 공식 안내](https://www.linkedin.com/help/linkedin/answer/a540837/add-sections-to-your-profile)

## 로컬에서 확인하기

Python 3.12 이상을 사용하세요. 별도의 패키지 설치는 필요하지 않습니다.

```sh
python3.12 scripts/build.py --offline
python3.12 -m http.server 8765 --directory dist
```

브라우저에서 [로컬 미리보기](http://localhost:8765/)를 열면 됩니다. `build/linkedin-copy.txt`는 복사해 쓸 문구입니다. PPT는 자동으로 생성하거나 배포하지 않습니다. `--offline`을 생략하면 GitHub API에서 공개 저장소를 조회합니다.
