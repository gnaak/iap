## 애플 구독 상품 관련 로직

### 공통

```python
MEDIA_ROOT = settings.MEDIA_ROOT
APPLE_STORE_BASE_URL="https://api.appstoreconnect.apple.com"
APPLE_STORE_APP_ID=settings.apple_store_app_id
```

### 생성

**생성 흐름**

```python
  async def create_apple_subs(
          self,
          client: httpx.AsyncClient,
          product_id: str,
          product_name: str,
          description: str,
          price: int,
          monthly: int
      ):
      """
      Apple 구독 상품 생성
      1. 구독 그룹 생성
      2. 구독 그룹 현지화 정보 설정
      3. 구독 그룹 내 구독 상품 메타데이터 생성
      4. 구독 상품 사용 가능 지역 설정
      5. 구독 상품 가격 설정
      6. 구독 상품 현지화 정보 설정
      7. 구독 상품 스크린샷 등록
      8. 구독 그룹 심사 등록
      9. 구독 상품 심사 등록
      """

      # 1. 구독 그룹 생성
      subscription_group_id = await self.create_apple_subs_group(client)

      # 2. 구독 그룹 현지화 정보 설정
      await self.create_apple_subs_group_localization(client, subscription_group_id)

      # 3. 구독 그룹 내 구독 상품 메타데이터 생성
      subscription_id = await self.create_apple_subs_metadata(client, subscription_group_id, product_id, product_name, description, monthly)
      print("구독 상품 메타 데이터 생성 성공")

      # 4. 구독 상품 사용 가능 지역 설정
      await self.create_apple_subs_availability(client, subscription_id)
      print("구독 상품 지역 설정 성공!")

      # 5. 구독 상품 가격 설정
      await self.create_apple_subs_price(client, subscription_id, price)
      print("구독 상품 가격 설정 성공")

      # 6. 구독 상품 현지화 정보 설정
      await self.create_apple_subs_localization(client, subscription_id, product_name, description)
      print("구독 상품 현지화 정보 설정 성공")

      # 7. 구독 상품 스크린샷 등록
      await self.create_apple_subs_screenshot(client, subscription_id)
      print("개별 상품 스크린샷 등록 성공")

      # 8. 구독 그룹 심사 등록
      # await submit_apple_subs_group_review(client, subscription_group_id)

      # 9. 구독 상품 심사 등록
      await self.submit_apple_subs_review(client, subscription_id)
      print("개별 상품 심사 등록 성공")

      return subscription_id
```

---

**구독 그룹 생성**

- 구독 그룹 생성을 통해 얻는 `id`값을 `subscription_group_id`로 사용
- 구독 그룹 1회 생성 이후 동일한 `subscription_group_id` 사용해도 무방

```python
async def create_apple_subs_group(self, client: httpx.AsyncClient) -> int:
    """
    Apple 구독 그룹 생성
    1회만 호출하여 subscription_group_id 저장 후, 동일 ID로 호출
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionGroups"
    payload = {
        "data": {
            "type": "subscriptionGroups",
            "attributes": {
                "referenceName": "LANGBRIDGE SUBSCRIPTION GROUP"
            },
            "relationships": {
                "app": {
                    "data": {
                        "type": "apps",
                        "id": APPLE_STORE_APP_ID
                    }
                }
            }
        }
    }
    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    data = response.json()
    return data["data"]["id"]
```

---

**구독 그룹 현지화 설정**

- 마찬가지로 동일한 구독 그룹 사용 시 최초 1회만 호출

```python
async def create_apple_subs_group_localization(
        self,
        client: httpx.AsyncClient,
        subscription_group_id: int
    ) -> None:
    """
    Apple 구독 그룹 현지화 정보 설정
    1회만 호출하여 등록 해두면 추후 호출할 필요 없음
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionGroupLocalizations"
    payload = {
        "data": {
            "type": "subscriptionGroupLocalizations",
            "attributes": {
                "name": "랭브릿지 구독 상품 그룹",
                "locale": "ko",
            },
            "relationships": {
                "subscriptionGroup": {
                    "data": {
                        "type": "subscriptionGroups",
                        "id": subscription_group_id
                    }
                }
            }
        }
    }
    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    response.raise_for_status()
    return
```

---

**구독 상품 생성**

- 구독 상품 생성을 통해 얻는 `id`값을 `subscription_id`로 사용

```python
async def create_apple_subs_metadata(
        self,
        client: httpx.AsyncClient,
        subscription_group_id: int,
        product_id: str,
        product_name: str,
        description: str,
        monthly: int
    ) -> int:
    """
    Apple Subscriptions 메타데이터 생성
    """
    valid_months = {1, 3, 6, 12}
    if monthly not in valid_months:
        raise ValueError(f"결제 주기는 {valid_months}개월 중 하나여야 합니다.")

    period_map = {
        1: "ONE_MONTH",
        3: "THREE_MONTHS",
        6: "SIX_MONTHS",
        12: "ONE_YEAR"
    }

    period = period_map[monthly]
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptions"
    payload = {
        "data": {
            "type": "subscriptions",
            "attributes": {
                "name": product_name,
                "productId": product_id,
                "subscriptionPeriod": period,  # ONE_MONTH, TWO_MONTHS, THREE_MONTHS, SIX_MONTHS, ONE_YEAR
                "reviewNote": description,
                "groupLevel": 1,
            },
            "relationships": {
                "group": {
                    "data": {
                        "type": "subscriptionGroups",
                        "id": subscription_group_id
                    }
                }
            }
        }
    }
    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    data = response.json()
    return data["data"]["id"]
```

---

**구독 상품 사용 가능 지역 설정**

```python
async def create_apple_subs_availability(
        self,
        client: httpx.AsyncClient,
        subscription_id: int
    ) -> None:
    """
    Apple Subscriptions 사용 가능 지역 설정
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionAvailabilities"
    payload = {
        "data": {
            "type": "subscriptionAvailabilities",
            "attributes": {
                "availableInNewTerritories": False,
            },
            "relationships": {
                "availableTerritories": {
                    "data": [{
                        "type": "territories",
                        "id": "KOR",
                    }]
                },
                "subscription": {
                    "data": {
                        "type": "subscriptions",
                        "id": subscription_id,
                    }
                }
            }
        }
    }
    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    response.raise_for_status()
    return
```

---

**개별 상품 가격 설정**

- 애플 구독 상품 가격 설정은 1. 사용 가능한 가격 ID 조회, 2. 구독 상품 가격 설정 3. 다른 국가 가격 ID 조회, 4. 다른 국가 상품 가격 설정으로 진행

```python
async def create_apple_subs_price(
        self,
        client: httpx.AsyncClient,
        subscription_id: int,
        price: int
    ) -> None:
    """
    Apple Subscriptions 사용 가능 가격 설정
    1. 구독 상품 가격 ID 조회
    2. 구독 상품 가격 설정
    3. 다른 국가 가격 ID 조회
    4. 다른 국가 상품 가격 설정
    """

    # 1. 구독 상품 가격 ID 조회
    price_point_id = await self.get_apple_subs_price_point_id(client, subscription_id, price)
    if not price_point_id:
        raise ValueError("선택하신 가격은 애플에서 지원하지 않습니다.")

    # 2. 구독 상품 가격 설정
    await self.set_apple_subs_price(client, subscription_id, price_point_id)

    # 3. 다른 국가 가격 ID 조회
    others = await self.get_apple_subs_price_point_id_all(client, price_point_id)

    # 4. 다른 국가 상품 가격 설정
    await self.set_apple_subs_price_all(client, subscription_id, others)

    return
```

<br>

**1. 사용 가능한 가격 ID 조회**

```python
async def get_apple_subs_price_point_id(
        self,
        client: httpx.AsyncClient,
        subscription_id: int,
        price: int) -> Optional[str]:
    """
    Apple Subscriptions 사용 가능 가격 조회
    """

    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptions/{subscription_id}/pricePoints?filter[territory]=KOR&include=territory&limit=100"

    response = await self.apple_service.call_apple_api(client, "GET", url)
    data=response.json()
    price_points = data["data"]
    target_price = price
    price_point_id = None

    for price_point in price_points:
        if price_point["attributes"]["customerPrice"] == str(target_price):
            price_point_id = price_point["id"]
            break
    if not price_point_id:
        raise ValueError("선택하신 가격은 애플에서 지원하지 않습니다.")
    return price_point_id
```

<br>

**2. 구독 상품 가격 설정**

```python
    async def set_apple_subs_price(
            self,
            client: httpx.AsyncClient,
            subscription_id: int,
            price_point_id: str
        ) -> None:
        """
        Apple Subscriptions 상품 가격 설정
        """
        url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionPrices"
        payload = {
            "data": {
                "type": "subscriptionPrices",
                "relationships": {
                    "subscription": {
                        "data": {
                            "type": "subscriptions",
                            "id": subscription_id,
                        }
                    },
                    "subscriptionPricePoint": {
                        "data": {
                            "type": "subscriptionPricePoints",
                            "id": price_point_id
                        }
                    }
                },
                "attributes": {
                    "preserveCurrentPrice": True
                }
            },
        }
        response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
        response.raise_for_status()
        return
```

<br>

**3. 다른 국가 가격 ID 조회**

- 공식 문서에는 전체 국가 설정해줄 필요가 없다고 나와있지만, 심사 신청이 불가능함

```python
async def get_apple_subs_price_point_id_all(
        self,
        client: httpx.AsyncClient,
        price_point_id: str
    ) -> List[Dict[str,str]]:
    """
    Apple Subscriptions 다른 국가 상품 ID 조회
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionPricePoints/{price_point_id}/equalizations?include=territory&limit=200"
    response = await self.apple_service.call_apple_api(client, "GET", url)
    data = response.json()
    result = []
    country_list = data["data"]
    for country in country_list:
        result.append({
            "price_point_id": country["id"],
            "country_code": country["relationships"]["territory"]["data"]["id"]
        })
    return result
```

<br>

**4.다른 국가 상품 가격 설정**

- 10개씩 병렬 처리/ 20개씩 돌렸을 때 429

```python
async def set_apple_subs_price_all(
        self,
        client: httpx.AsyncClient,
        subscription_id: int,
        others: list
    ) -> None:
    """
    Apple Subscriptions 다른 국가 가격 설정
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionPrices"
    semaphore = asyncio.Semaphore(10)
    async def post_one(other: dict):
        async with semaphore:
            payload = {
                "data": {
                    "type": "subscriptionPrices",
                    "relationships": {
                        "subscription": {
                            "data": {
                                "type": "subscriptions",
                                "id": subscription_id,
                            }
                        },
                        "subscriptionPricePoint": {
                            "data": {
                                "type": "subscriptionPricePoints",
                                "id": other["price_point_id"]
                            }
                        }
                    },
                },
            }

            response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
            response.raise_for_status()
            print(f"{other['country_code']} 성공!")

    tasks = [post_one(other) for other in others]
    await asyncio.gather(*tasks, return_exceptions=True)

    return
```

---

**구독 상품 현지화 정보 설정**

```python
async def create_apple_subs_localization(
        self,
        client: httpx.AsyncClient,
        subscription_id: int,
        product_name: str,
        description: str
    ) -> None:
    """
    Apple Subscriptions 현지화 정보 설정
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionLocalizations"
    payload = {
        "data": {
            "type": "subscriptionLocalizations",
            "attributes": {
                "locale": "ko",
                "name": product_name,
                "description": description
            },
            "relationships": {
                "subscription": {
                    "data": {
                        "type": "subscriptions",
                        "id": subscription_id
                    }
                }
            }
        }
    }
    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    response.raise_for_status()
    return
```

---

**구독 상품 스크린샷 등록**

- 구독 상품 스크린샷 등록도 1. 구독 상품 스크린샷 메타데이터 생성, 2. 구독 상품 스크린샷 업로드, 3. 구독 상품 업로드 스크린샷 커밋, 4. 구독 상품 업로드 스크린샷 상태 확인으로 진행

```python
async def create_apple_subs_screenshot(
        self,
        client: httpx.AsyncClient,
        subscription_id: int
    ) -> None:
    """
    Apple In-App Purchase 스크린샷 등록
    1. 구독 상품 스크린샷 메타데이터 생성
    2. 구독 상품 스크린샷 업로드
    3. 구독 상품 업로드 스크린샷 커밋
    4. 구독 상품 업로드 스크린샷 상태 확인
    """

    # 1. 구독 상품 스크린샷 메타데이터 생성
    screenshot_info = await self.create_apple_subs_screenshot_metadata(client, subscription_id)
    screenshot_id = screenshot_info["id"]
    upload_ops = screenshot_info["method"]

    if not upload_ops:
        raise ValueError(f"업로드 오퍼레이션이 없습니다.")

    # 2. 구독 상품 스크린샷 업로드
    upload_op = upload_ops[0]
    await self.upload_apple_subs_screenshot(client, upload_op)

    # 3. 구독 상품 스크린샷 커밋
    await self.commit_apple_subs_screenshot(client, screenshot_id)

    # 4. 구독 상품 스크린샷 상태 확인
    await self.check_apple_subs_screenshot(client, screenshot_id)

    return
```

<br>

**1. 구독 상품 스크린샷 메타 데이터 생성**

```python
async def create_apple_subs_screenshot_metadata(
        self,
        client: httpx.AsyncClient,
        subscription_id: int
    ) -> Dict[str, Any]:
    """
    Apple Subscriptions 스크린샷 메타 데이터 생성
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionAppStoreReviewScreenshots"

    # TODO: 실제 업로드 하는 스크린샷으로 나중에 바꿔야 할수도
    file_path = MEDIA_ROOT / "sub_screenshot.png"
    file_name = file_path.name
    file_size = file_path.stat().st_size

    payload = {
        "data": {
            "type": "subscriptionAppStoreReviewScreenshots",
            "attributes": {
                "fileName": file_name,
                "fileSize": file_size
            },
            "relationships": {
                "subscription": {
                    "data": {
                        "type": "subscriptions",
                        "id": subscription_id,
                    }
                },
            }
        }
    }

    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    data = response.json()
    screenshot_id = data["data"]["id"]
    upload_operation = data["data"]["attributes"]["uploadOperations"]
    return {"id": screenshot_id, "method": upload_operation}
```

<br>

**2. 스크린샷 업로드**

```python
async def upload_apple_subs_screenshot(
        client: httpx.AsyncClient,
        upload_op: dict
    ) -> None:
    """
    Apple Subscriptions 스크린샷 업로드
    """
    url = upload_op["url"]
    request_header = upload_op["requestHeaders"][0]
    headers = {
        request_header["name"]: request_header["value"]
    }

    file_path = MEDIA_ROOT / "sub_screenshot.png"

    with file_path.open("rb") as f:
        content=f.read()

    if not content:
        raise ValueError("파일을 읽을 수 없습니다.")


    response = await client.put(url, data=content, headers=headers)
    response.raise_for_status()
    return
```

<br>

**3. 업로드 스크린샷 커밋**

```python
async def commit_apple_subs_screenshot(
        self,
        client: httpx.AsyncClient,
        screenshot_id: str
    ) -> None:
    """
    Apple Subscription 업로드 스크린샷 커밋
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionAppStoreReviewScreenshots/{screenshot_id}"
    payload = {
        "data": {
            "type": "subscriptionAppStoreReviewScreenshots",
            "id": screenshot_id,
            "attributes": {
                "uploaded": True
            },
        }
    }
    response = await self.apple_service.call_apple_api(client, "PATCH", url, json=payload)
    response.raise_for_status()
    return
```

<br>

**4. 업로드 스크린샷 상태 확인**

```python
async def check_apple_subs_screenshot(
        self,
        client: httpx.AsyncClient,
        screenshot_id: str
    ) -> None:
    """
    Apple Subscription 업로드 스크린샷 상태 확인
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionAppStoreReviewScreenshots/{screenshot_id}"
    start = time.time()
    interval = 5
    timeout = 60
    while True:
        response = await self.apple_service.call_apple_api(client, "GET", url)
        response.raise_for_status()
        data = response.json()
        status = data["data"]["attributes"]["assetDeliveryState"]["state"]
        if status == "COMPLETE":
            return
        if time.time() - start > timeout:
            raise TimeoutError("기다리는중...")
        await asyncio.sleep(interval)
```

---

**구독 그룹 심사 등록**

- 위의 과정이 모두 끝나면 심사 제출 가능
- 마찬가지로 최초 1회 호출

```python
async def submit_apple_subs_group_review(
        self,
        client: httpx.AsyncClient,
        subscription_group_id: int
    ) -> None:
    """
    Apple In-App Purchase 심사 등록
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionGroupSubmissions"
    payload = {
        "data": {
            "type": "subscriptionGroupSubmissions",
            "relationships": {
                "subscriptionGroup": {
                    "data": {
                        "id": subscription_group_id,
                        "type": "subscriptionGroups"
                    }
                }
            }

        }
    }

    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    response.raise_for_status()
    return
```

---

**개별 상품 심사 등록**

- 위의 과정이 모두 끝나면 심사 제출 가능

```python
async def submit_apple_subs_review(
        self,
        client: httpx.AsyncClient,
        subscription_id: int
    ) -> None:
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionSubmissions"
    payload = {
        "data": {
            "type": "subscriptionSubmissions",
            "relationships": {
                "subscription": {
                    "data": {
                        "id": subscription_id,
                        "type": "subscriptions"
                    }
                }
            }

        }
    }
    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    response.raise_for_status()
    return
```

---

### 조회

- 조회의 경우 관리자 페이지에서 생성하지 않은 경우, 혹은 애플 상품의 심사 상태를 확인하기 위해서 사용
- 상품명, 가격 외에는 조회하는게 큰 의미가 없어 상품 가격 조회만 추가

**구독 상품 조회**

- 개별 구독 상품 가격 조회를 위해서 1. 앱 내 모든 구독 그룹 조회, 2. 개별 구독 그룹 내 모든 구독 상품 조회 순으로 진행
- 현재 이 방식은 구독 그룹이 여러개로 나누어져 있어서 진행, 구독 그룹 1개 내에 다수의 구독 상품이 존재한다면 2번부터 진행

```python
async def get_apple_subs(self, client: httpx.AsyncClient) -> Dict:
    """
    Apple Subscriptions 상품 가격 조회
    1. 앱 내 모든 구독 그룹 조회
    2. 개별 구독 그룹 내 모든 구독 상품 조회
    """

    # 1. 앱 내 모든 구독 그룹 조회
    raw_subs_group_data = await self.get_apple_subs_group(client)

    # 1-1. 구독 그룹 필요한 정보만 추출 [{ "id" : 1234 }, { "id" : 2345 }]
    normalized_subs_group_list = self.extract_subs_group_data(raw_subs_group_data)

    total_subs_info = []

    # 2. 개별 구독 그룹 내 모든 구독 상품 조회
    for normalized_subs_group in normalized_subs_group_list:
        subscription_group_id = normalized_subs_group["id"]
        # [{'name': '테스트', 'description': '테스트', 'monthly': 'ONE_MONTH', 'product_id': 'sub.1.600p.20260119133934', 'state': 'MISSING_METADATA', 'id': '6757996402'}]
        subs_datas = await self.get_apple_subs_group_detail(client, subscription_group_id)
        # 2-1. 구독 상품 필요한 데이터 추출
        normalized_subs_list = self.extract_subs_data(subs_datas)
        # 2-2. 구독 상품 가격 정보 추가
        normalized_subs_list_price_added = await self.get_apple_subs_detail(client, normalized_subs_list)
        total_subs_info.append(normalized_subs_list_price_added)

    return total_subs_info
```

<br>

**1. 앱 내 모든 구독 그룹 조회**

```python
async def get_apple_subs_group(self, client: httpx.AsyncClient) -> Dict:
    url = f"{APPLE_STORE_BASE_URL}/v1/apps/{APPLE_STORE_APP_ID}/subscriptionGroups"
    response = await self.apple_service.call_apple_api(client, "GET", url)
    data = response.json()
    return data
```

<br>

**1-1. 응답값 중 필요한 영역 추출**

```python
def extract_subs_group_data(data: dict) -> List:
    result = []
    for item in data.get("data", []):
        id = item.get("id")
        result.append({ "id": id })
    return result
```

<br>

**2. 구독 그룹 내 모든 구독 상품 조회**

```python
async def get_apple_subs_group_detail(
        self,
        client: httpx.AsyncClient,
        subscription_group_id: int
    ) -> List:
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionGroups/{subscription_group_id}/subscriptions"
    response = await self.apple_service.call_apple_api(client, "GET", url)
    data = response.json()
    return data["data"]
```

<br>

**2-1. 응답값 중 필요한 영역 추출**

```python
def extract_subs_data(data: list) -> List:
    result = []
    for item in data:
        iap_id = item.get("id")
        attr = item.get("attributes", {})
        result.append({
            "iap_id": iap_id,
            "name": attr.get("name"),
            "description": attr.get("reviewNote"),
            "monthly" : attr.get("subscriptionPeriod"),
            "product_id": attr.get("productId"),
            "state": attr.get("state"),
        })
    return result
```

<br>

**2-2. 구독 상품 가격 조회**

- 구독 상품 가격 조회는 1. 구독 상품 상세 조회, 2. 구독 상품 가격 조회 순으로 진행

```python
async def get_apple_subs_detail(self, client, normalized_subs_list):
    """
    Apple Subscriptions 상품 가격 조회
    1. 구독 상품 상세 조회
    2. 구독 상품 가격 조회
    """

    # 1. 구독 상품 가격 ID 조회
    price_info_added = await self.get_apple_subs_detail_price_point(client, normalized_subs_list)

    # 2. 구독 상품 가격 조회
    total_data = await self.get_apple_subs_detail_price(client, price_info_added)

    return total_data
```

<br>

**2-2-1. 구독 상품 상세 조회**

```python
async def get_apple_subs_detail_price_point(
        self,
        client: httpx.AsyncClient, 
        normalized_subs_list: list
    ) -> List:
    for normalized_subs in normalized_subs_list:
        iap_id = normalized_subs["iap_id"]
        url = f"{APPLE_STORE_BASE_URL}/v1/subscriptions/{iap_id}/prices?filter[territory]=KOR&include=subscriptionPricePoint"
        response = await self.apple_service.call_apple_api(client, "GET", url)
        datas = response.json()
        normalized_subs["price_point_id"] = None
        product_price_point_info = datas["data"][0]
        normalized_subs["price_point_id"]=product_price_point_info["relationships"]["subscriptionPricePoint"]["data"]["id"] 
    return normalized_subs_list
```

<br>

**2-2-2. 구독 상품 가격 조회**

```python
async def get_apple_subs_detail_price(
        self,
        client: httpx.AsyncClient,
        price_info_added: list
    ) -> List:
    for item in price_info_added:
        iap_id = item["iap_id"]
        url = f"{APPLE_STORE_BASE_URL}/v1/subscriptions/{iap_id}/pricePoints?filter[territory]=KOR&include=territory&limit=400"
        response = await self.apple_service.call_apple_api(client, "GET", url)
        datas = response.json()
        for data in datas["data"]:
            if data["id"] == item["price_point_id"]:
                item["price"] = data["attributes"]["customerPrice"]
                break

    return price_info_added
```

---

### 수정

- 가격 수정의 경우 가격 생성과 동일하게 진행
- 구독 상품의 경우 심사 승인 이후 즉시 가격 수정 불가

**구독 상품 상품명 수정**

```python
async def update_apple_subs(
        self,
        client: httpx.AsyncClient,
        iap_id: int,
        product_name: str,
    ) -> None:
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptions/{iap_id}"
    payload = {
        "data": {
            "type": "subscriptions",
            "id": iap_id,
            "attributes": {
                "name": product_name,
            }
        }
    }
    response = await self.apple_service.call_apple_api(client, "PATCH", url, json=payload)
    response.raise_for_status()
    return
```

---

**구독 상품 가격 수정**
- 가격 수정도 가격 생성과 마찬가지로 1. 사용 가능 ID 조회, 2. 가격 수정으로 진행
- 미래 변경 시점을 받아서 (최소 하루 이상) 미래 시점에 가격 수정

```python
async def update_apple_subs_price(
        self,
        client: httpx.AsyncClient, 
        subscription_id: int, 
        price: int,
        raised: bool
    ) -> None:
    """
    Apple Subscriptions 사용 가능 가격 설정
    1. 구독 상품 가격 ID 조회
    2. 구독 상품 가격 설정 
    """

    # 1. 구독 상품 가격 ID 조회
    price_point_id = await self.get_apple_subs_price_point_id(client, subscription_id, price)
    if not price_point_id:
        raise ValueError("선택하신 가격은 애플에서 지원하지 않습니다.")

    # 2. 구독 상품 가격 설정
    await self.update_apple_og_subs_price(client, subscription_id, price_point_id, raised)

    return 
```

<br>

**2. 가격 수정**
- 구독 상품 가격 ID 조회는 생성과 동일한 함수 호출 
- 구독 상품 가격 수정의 경우 모든 국가 진행할 필요 없음

```python
async def update_apple_og_subs_price(
        self,
        client: httpx.AsyncClient, 
        subscription_id: int, 
        price_point_id: str,
        raised: bool,
        start_date: date,
    ) -> None:
    """
    Apple Subscriptions 상품 가격 설정
    """
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptionPrices"
    payload = {
        "data": {
            "type": "subscriptionPrices",
            "relationships": {
                "subscription": {
                    "data": {
                        "type": "subscriptions", 
                        "id": subscription_id,            
                    }
                },
                "subscriptionPricePoint": {
                    "data": {
                        "type": "subscriptionPricePoints",
                        "id": price_point_id            
                    }
                },
            },
            "attributes": {
                "preserveCurrentPrice": raised,
                "startDate": start_date.isoformat()
            }
        },
    }
    response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
    response.raise_for_status()
    return
```

---

### 삭제

- 삭제의 경우 구독 상품 심사 승인 전에만 가능

```python
async def delete_apple_subs(self, client, iap_id):
    url = f"{APPLE_STORE_BASE_URL}/v1/subscriptions/{iap_id}"
    response = await self.apple_service.call_apple_api(client, "DELETE", url)
    response.raise_for_status()
```

---

### 더보기

- [애플 공통 로직](https://github.com/gnaak/iap/tree/main/backend/app/module/infra/apple/iap)
- [애플 개별 상품 API](https://github.com/gnaak/iap/blob/main/backend/app/module/infra/apple/iap/iap)
