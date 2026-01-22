## In-App Purchase

### 프로젝트 소개 (Introduction)

- **프로젝트 이름**: In-App Purchase
- **설명**: 구글/애플 API를 사용한 인앱 결제 API

<br>

### 프로젝트 구조 (Project Structure)

```bash
📁 backend
 ├── 📁 app
 │    ├── 📁 core/config
 │    │    ├── 📄 redis.tsx            // redis 기본 설정
 │    │    └── 📄 settings.tsx         // app 전체 기본 설정
 │    ├── 📁 media
 │    │   ├── 📄 screenshot.png        // 애플 개별 상품 스크린샷
 │    │   └── 📄 sub_screenshot.pnt    // 애플 구독 상품 스크린샷
 │    └── 📁 module/infra
 │        ├── 📁 apple
 │        │    └── 📁 iap/iap_service.py                       // 애플 개별 상품 관련 서비스 로직
 │        │    └── 📁 subscriptions/subscription_service.py    // 애플 구독 상품 관련 서비스 로직
 │        │    └── 📄 apple_service                            // 애플 관련 서비스 로직
 │        ├── 📁 google
 │        └── 📁 redis/redis.py    // redis 서비스 로직
 └── 📄 .env
```

<br>

### 더보기

- [애플 공통 로직](https://github.com/gnaak/iap/tree/main/backend/app/module/infra/apple/iap)
- [애플 개별 상품 API](https://github.com/gnaak/iap/blob/main/backend/app/module/infra/apple/iap/iap)
- [애플 구독 상품 API](https://github.com/gnaak/iap/tree/main/backend/app/module/infra/apple/iap/subscriptions)

<br>

### 참고 자료 (References)

- [Apple Developer](https://developer.apple.com/documentation)

<br>

### 라이선스 (License)

본 가이드는 MIT 라이선스 하에 공개합니다

- 공유 복제, 배포, 포맷 변경, 전송, 전시, 공연, 방송할 수 있습니다.
- 변경 리믹스, 변형, 2차적 저작물 작성 및 영리목적의 이용이 가능합니다.
