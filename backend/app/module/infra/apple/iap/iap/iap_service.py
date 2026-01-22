from app.core.config.settings import settings
from app.module.infra.apple.apple_service import APPLEService
import httpx
from typing import Optional, Dict, Any, List
import time
import asyncio

MEDIA_ROOT = settings.MEDIA_ROOT
APPLE_STORE_BASE_URL="https://api.appstoreconnect.apple.com"
APPLE_STORE_APP_ID=settings.apple_store_app_id

class APPLEIAPService:
    def __init__(self, apple_service: APPLEService):
        self.apple_service = apple_service

    # ================================  생성  ================================
    async def create_apple_inapp(
            self,
            client: httpx.AsyncClient, 
            product_id: str, 
            product_name: str, 
            description: str, 
            price: int
        ):
        """
        Apple 개별 상품 생성 
        1. 개별 상품 생성(메타 데이터)
        2. 개별 상품 사용 가능 지역 설정
        3. 개별 상품 가격 설정
        4. 개별 상품 현지화 정보 설정
        5. 개별 상품 스크린샷 등록
        6. 개별 상품 심사 등록
        """

        # 1. 개별 상품 생성 
        iap_id = await self.create_apple_inapp_metadata(client, product_id, product_name, description)
        print("개별 상품 메타 데이터 생성 성공")

        # 2. 개별 상품 사용 가능 지역 설정
        await self.create_apple_inapp_availability(client, iap_id)
        print("개별 상품 지역 설정 성공!")

        # 3. 개별 상품 가격 설정
        await self.create_apple_inapp_price(client, iap_id, price)
        print("개별 상품 가격 설정 성공")

        # 4. 개별 상품 현지화 정보 설정 
        await self.create_apple_inapp_localization(client, iap_id, product_name, description)
        print("개별 상품 현지화 정보 설정 성공")

        # 5. 개별 상품 스크린샷 등록
        await self.create_apple_inapp_screenshot(client, iap_id)
        print("개별 상품 스크린샷 등록 성공")

        # 6. 개별 상품 심사 등록 
        await self.submit_apple_inapp_review(client, iap_id)
        print("개별 상품 심사 등록 성공")

        return iap_id

    async def create_apple_inapp_metadata(
            self,
            client: httpx.AsyncClient,
            product_id: str, 
            product_name: str, 
            description: str
        ) -> int:
        """
        Apple In-App Purchase 메타데이터 생성
        """

        url = f"{APPLE_STORE_BASE_URL}/v2/inAppPurchases"
        payload = {
            "data": {
                "type": "inAppPurchases",
                "attributes": {
                    "name": product_name.strip()[:150],
                    "productId": product_id,
                    "inAppPurchaseType": "CONSUMABLE",
                    "reviewNote": (description or " ").strip()[:1000],
                },
                "relationships": {
                    "app": {
                        "data": {
                            "type": "apps",
                            "id": APPLE_STORE_APP_ID,
                        }
                    }
                }
            }
        }

        response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
        data=response.json()
        return data["data"]["id"]

    async def create_apple_inapp_availability(
            self,
            client: httpx.AsyncClient, 
            iap_id: int
        ):
        """
        Apple In-App Purchase 사용 가능 지역 설정
        """
        
        url = f"{APPLE_STORE_BASE_URL}/v1/inAppPurchaseAvailabilities"
        payload = {
            "data": {
                "type": "inAppPurchaseAvailabilities",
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
                    "inAppPurchase": {
                        "data": {
                            "type": "inAppPurchases",
                            "id": iap_id,
                        }
                    }
                }
            }
        }
        response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
        response.raise_for_status()
        return 

    async def create_apple_inapp_price(
            self,
            client: httpx.AsyncClient, 
            iap_id: int, 
            price: int) -> None:
        """
        Apple In-App Purchase 사용 가능 가격 설정
        1. 개별 상품 가격 ID 조회
        2. 개별 상품 가격 설정 
        """

        # 1. 개별 상품 가격 ID 조회
        price_point_id = await self.get_apple_inapp_price_point_id(client, iap_id, price)
        if not price_point_id:
            raise ValueError("선택하신 가격은 애플에서 지원하지 않습니다.")

        # 2. 개별 상품 가격 설정
        await self.set_apple_inapp_price(client, iap_id, price_point_id)


    async def get_apple_inapp_price_point_id(
            self,
            client: httpx.AsyncClient, 
            iap_id: int, 
            price: int) -> Optional[str]:
        """
        Apple In-App Purchase 사용 가능 가격 조회
        """

        url = f"{APPLE_STORE_BASE_URL}/v2/inAppPurchases/{iap_id}/pricePoints?filter[territory]=KOR&include=territory&limit=100"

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
        
    async def set_apple_inapp_price(
            self,
            client: httpx.AsyncClient, 
            iap_id: int, 
            price_point_id: str
        ) -> None:
        """
        Apple In-App Purchase 개별 상품 가격 설정
        """
        url = f"{APPLE_STORE_BASE_URL}/v1/inAppPurchasePriceSchedules"
        payload = {
            "data": {
                "type": "inAppPurchasePriceSchedules", 
                "relationships": {
                    "baseTerritory": {
                        "data": {
                            "type": "territories", 
                            "id": "KOR",          
                        }
                    },
                    "inAppPurchase": {
                        "data": {
                            "type": "inAppPurchases", 
                            "id": iap_id,             
                        }
                    },
                    "manualPrices": {
                        "data": [
                            {
                            "type": "inAppPurchasePrices", 
                            "id": "${price1}"                
                            }
                        ]
                    }
                },
            },
            "included": [
                {
                    "type": "inAppPurchasePrices",
                    "id": "${price1}",      
                    "attributes": {},
                    "relationships": {
                        "inAppPurchaseV2": {
                            "data": {
                                "type": "inAppPurchases",
                                "id": iap_id
                            }
                        },
                        "inAppPurchasePricePoint": {
                            "data": {
                                "type": "inAppPurchasePricePoints",
                                "id": price_point_id
                            }
                        }
                    }
                }
            ]
        }
        response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
        response.raise_for_status()
        return

    async def create_apple_inapp_localization(
            self,
            client: httpx.AsyncClient, 
            iap_id: int, 
            product_name: str, 
            description: str
        ) -> None:
        """
        Apple In-App Purchase 현지화 정보 설정
        """
        url = f"{APPLE_STORE_BASE_URL}/v1/inAppPurchaseLocalizations"
        payload = {
            "data": {
                "type": "inAppPurchaseLocalizations",
                "attributes": {
                    "locale": "ko",
                    "name": product_name,
                    "description": description
                },
                "relationships": {
                    "inAppPurchaseV2": {
                        "data": {
                            "type": "inAppPurchases",
                            "id": iap_id
                        }
                    }
                }
            }
        }
        response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
        response.raise_for_status()

    async def create_apple_inapp_screenshot(
            self,
            client: httpx.AsyncClient, 
            iap_id: int
        ) -> None:
        """
        Apple In-App Purchase 스크린샷 등록
        1. 개별 상품 스크린샷 메타데이터 생성
        2. 개별 상품 스크린샷 업로드 
        3. 개별 상품 업로드 스크린샷 커밋 
        4. 개별 상품 업로드 스크린샷 상태 확인 
        """

        # 1. 개별 상품 스크린샷 메타데이터 생성
        screenshot_info = await self.create_apple_inapp_screenshot_metadata(client, iap_id)
        screenshot_id = screenshot_info["id"]
        upload_ops = screenshot_info["method"]

        if not upload_ops:
            raise ValueError(f"업로드 오퍼레이션이 없습니다.")

        # 2. 개별 상품 스크린샷 업로드 
        upload_op = upload_ops[0]
        await self.upload_apple_inapp_screenshot(client, upload_op)

        # 3. 개별 상품 스크린샷 커밋 
        await self.commit_apple_inapp_screenshot(client, screenshot_id)

        # 4. 개별 상품 스크린샷 상태 확인
        await self.check_apple_inapp_screenshot(client, screenshot_id)


    async def create_apple_inapp_screenshot_metadata(
            self,
            client: httpx.AsyncClient,
            iap_id: int
        ) -> Dict[str, Any]:
        """
        Apple In-App Purchase 스크린샷 메타 데이터 생성
        """
        url = f"{APPLE_STORE_BASE_URL}/v1/inAppPurchaseAppStoreReviewScreenshots"

        # TODO: 실제 업로드 하는 스크린샷으로 나중에 바꿔야 할수도
        file_path = MEDIA_ROOT / "screenshot.png"
        file_name = file_path.name
        file_size = file_path.stat().st_size

        payload = {
            "data": {
                "type": "inAppPurchaseAppStoreReviewScreenshots",
                "attributes": {
                    "fileName": file_name,
                    "fileSize": file_size
                },
                "relationships": {
                    "inAppPurchaseV2": {
                        "data": {
                            "type": "inAppPurchases",
                            "id": iap_id,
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

    async def upload_apple_inapp_screenshot(
            self,
            client: httpx.AsyncClient, 
            upload_op: dict
        ) -> None:
        """
        Apple In-App Purchase 스크린샷 업로드 
        """
        url = upload_op["url"]
        request_header = upload_op["requestHeaders"][0]
        headers = {
            request_header["name"]: request_header["value"]
        }

        file_path = MEDIA_ROOT / "screenshot.png"

        with file_path.open("rb") as f:
            content=f.read()
        
        if not content:
            raise ValueError("파일을 읽을 수 없습니다.")
        

        response = await client.put(url, data=content, headers=headers)
        response.raise_for_status()
        return

    async def commit_apple_inapp_screenshot(
            self,
            client: httpx.AsyncClient, 
            screenshot_id: str
        ) -> None:
        """
        Apple In-App Purchase 업로드 스크린샷 커밋 
        """
        url = f"{APPLE_STORE_BASE_URL}/v1/inAppPurchaseAppStoreReviewScreenshots/{screenshot_id}"
        payload = {
            "data": {
                "type": "inAppPurchaseAppStoreReviewScreenshots",
                "id": screenshot_id,
                "attributes": {
                    "sourceFileChecksum":"",
                    "uploaded": True
                },
            }
        }
        response = await self.apple_service.call_apple_api(client, "PATCH", url, json=payload)
        response.raise_for_status()
        return 

    async def check_apple_inapp_screenshot(
            self,
            client: httpx.AsyncClient, 
            screenshot_id: str
        ) -> None:
        """
        Apple In-App Purchase 업로드 스크린샷 상태 확인 
        """
        url = f"{APPLE_STORE_BASE_URL}/v1/inAppPurchaseAppStoreReviewScreenshots/{screenshot_id}"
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

    async def submit_apple_inapp_review(
            self,
            client: httpx.AsyncClient, 
            iap_id: int
        ) -> None:
        """
        Apple In-App Purchase 심사 등록
        """
        url = f"{APPLE_STORE_BASE_URL}/v1/inAppPurchaseSubmissions"
        payload = {
            "data": {
                "type": "inAppPurchaseSubmissions",
                "relationships": {
                    "inAppPurchaseV2": {
                        "data": {
                            "type": "inAppPurchases",
                            "id": iap_id,
                        }
                    },
                }
            }
        }

        response = await self.apple_service.call_apple_api(client, "POST", url, json=payload)
        response.raise_for_status()
        return
    # =========================================================================
    # ================================  조회  ==================================
    async def get_apple_inapp(self, client: httpx.AsyncClient) -> List:
        """
        Apple In-App Purchase 상품 가격 조회
        1. 개별 상품 상세 조회 
        2. 개별 상품 가격 조회
        """

        # 1. 개별 상품 상세 조회
        raw_inapp_data = await self.get_apple_inapp_detail(client)

        # 1-1. 필요한 부분만 추출
        normalized_inapp_list = self.extract_data(raw_inapp_data)

        # 2. 개별 상품 가격 조회
        normalized_inapp_list_price_added = await self.get_apple_inapp_price(client, normalized_inapp_list)

        return normalized_inapp_list_price_added

    async def get_apple_inapp_detail(self, client: httpx.AsyncClient) -> List:
        """
        Apple In-App Purchase 상품 가격 조회
        
        """
        url=f"{APPLE_STORE_BASE_URL}/v1/apps/{APPLE_STORE_APP_ID}/inAppPurchasesV2"
        response = await self.apple_service.call_apple_api(client, "GET", url)
        data = response.json()
        return data["data"]

    def extract_data(data: list) -> List:
        result = []
        for item in data:
            iap_id = item.get("id")
            attr = item.get("attributes", {})
            result.append({
                "iap_id": iap_id,
                "name": attr.get("name"),
                "product_id": attr.get("productId"),
                "state": attr.get("state")
            })
        return result

    async def get_apple_inapp_price(self, client: httpx.AsyncClient, normalized_list: list) -> List:
        for normalized in normalized_list:
            iap_id = normalized["iap_id"]
            url = f"{APPLE_STORE_BASE_URL}/v1/inAppPurchasePriceSchedules/{iap_id}/manualPrices?filter[territory]=KOR&include=inAppPurchasePricePoint,territory"
            response = await self.apple_service.call_apple_api(client, "GET", url)
            data = response.json()
            price = None
            for item in data.get("included", []):
                if item.get("type") == "inAppPurchasePricePoints":
                    price=item["attributes"]["customerPrice"]
                    break
            normalized["price"] = price
        
        return normalized_list

    # =========================================================================
    # ================================  수정  ================================
    async def update_apple_inapp(
            self,
            client: httpx.AsyncClient, 
            iap_id: int, 
            product_name: str, 
        ) -> None:
        url = f"{APPLE_STORE_BASE_URL}/v2/inAppPurchases/{iap_id}"    
        payload = {
            "data": {
                "type": "inAppPurchases",
                "id": iap_id,
                "attributes": {
                    "name": product_name,
                }
            }
        }    
        response = await self.call_apple_api(client, "PATCH", url, json=payload)
        response.raise_for_status()
        return 

    # =========================================================================
    # ================================  삭제  =================================
    async def delete_apple_inapp(self, client, iap_id):
        url = f"{APPLE_STORE_BASE_URL}/v2/inAppPurchases/{iap_id}"
        response = await self.call_apple_api(client, "DELETE", url)
        response.raise_for_status()
    # =========================================================================