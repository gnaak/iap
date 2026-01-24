import time
import jwt
import httpx
from datetime import date
from fastapi import Request
from sqlalchemy.orm import Session

from app.core.config.settings import settings
from app.module.infra.redis.redis import save_apple_jwt, load_apple_jwt, delete_apple_jwt
from app.module.infra.apple.iap.iap.iap_service import APPLEIAPService
from app.module.infra.apple.iap.subscriptions.subscription_service import APPLESUBSService
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type, RetryError

from fastapi import HTTPException

class APPLEService:
    def __init__(self, iap_service: APPLEIAPService, subscription_service:APPLESUBSService, inapp_apple_repository: "SOMEREPOSITORY"):
        self.iap_service = iap_service
        self.subscription_service = subscription_service
        self.apple_repository = inapp_apple_repository

    def generate_apple_jwt():
        """
        App Store Connect API용 JWT 생성(유효기간 19분)
        생성 후 redis 저장 처리
        """
        try:
            with open (settings.apple_store_key_path, "r") as f:
                private_key = f.read().strip()

        except FileNotFoundError:
            raise RuntimeError(f"Apple private key 파일을 찾을 수 없습니다: {settings.apple_store_key_path}")
        except Exception as e:
            raise RuntimeError(f"Apple private key 읽기 실패: {str(e)}")

        iat = int(time.time())
        exp = iat + 1140

        headers = {
            "alg": "ES256",
            "kid": settings.apple_store_key_id,
        }

        payload = {
            "iss": settings.apple_store_issuer_id,
            "iat": iat,
            "exp": exp,              
            "aud": "appstoreconnect-v1",
        }

        try:
            token = jwt.encode(
                payload,
                private_key,
                algorithm="ES256",
                headers=headers
            )

        except jwt.PyJWTError as e:
            raise RuntimeError(f"JWT 생성 실패: {str(e)}")

        save_apple_jwt(token)
        return token    

    async def call_apple_api(self, client: httpx.AsyncClient, method: str, url: str, **kwargs) -> httpx.Response:
        """
        Apple API 호출 공통 래퍼 (retry + 에러처리 + 토큰 자동 갱신)
        """
        @retry(
            retry=retry_if_exception_type(httpx.HTTPStatusError),
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            reraise=True,
            before_sleep=lambda rs: print(f"Apple API 재시도 ({rs.attempt_number}/3) | status={getattr(rs.outcome.exception(), 'response', None).status_code if rs.outcome.exception() else 'N/A'}")
        )
        async def inner_call():
            token = load_apple_jwt()
            if not token:
                token = self.generate_apple_jwt()
            
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            response = await client.request(method, url, headers=headers, **kwargs, timeout=30.0)
            if response.status_code == 401:
                delete_apple_jwt()
                raise httpx.HTTPStatusError(
                    message="Apple JWT invalid/expired",
                    request=response.request,
                    response=response
                )

            self.handle_apple_api_error(response)
            response.raise_for_status()
            return response
        try:
            return await inner_call()
        except RetryError as e:
            raise HTTPException(503, detail="Apple API 요청 실패 (재시도 횟수 초과)")
        
    async def create_apple_product(self, client: httpx.AsyncClient, request: Request, db: Session) -> None:
        """
        Apple 상품(개별/구독) 생성 및 DB 저장
        """
        try:
            body = await request.json()
        except Exception:
            raise ValueError("잘못된 JSON 요청")

        category=body.get("category")
        product_id=body.get("product_id")
        product_name=body.get("product_name")
        description=body.get("description")
        price=body.get("price")
        credit=body.get("credit")
        monthly=body.get("monthly")

        # 최소 필수값 검증
        required = ["category", "product_id", "product_name", "price"]
        missing = [f for f in required if body.get(f) is None]
        if missing:
            raise ValueError(f"필수 필드 누락: {', '.join(missing)}")
        if category not in ("single", "subscription"):
            raise ValueError("category는 'single' 혹은 'subscription'이여야 합니다.")

        iap_id = None

        try:
            if category == "single":
                iap_id = await self.iap_service.create_apple_inapp(client, product_id, product_name, description, price)
            else:
                iap_id = await self.subscription_service.create_apple_subs(client, product_id, product_name, description, price, monthly)
            
        except Exception as e:
            raise

        if not iap_id:
            raise RuntimeError("Apple 상품 ID 생성 실패")

        # await self.inapp_apple_repository.create_apple_product(db, product_name, price, credit, description, product_id, iap_id, monthly)
        return

    async def get_apple_product(self, client: httpx.AsyncClient, db: Session):
        # 개별 상품 조회 
        # [{ "id" : id }, { "id" : id }]
        apple_inapp_with_price = await self.iap_service.get_apple_inapp(client)

        # 구독 상품 조회
        # [[{ "id" : id }, { "id" : id }], [{ "id" : id }]]
        apple_subs_with_price = await self.subscription_service.get_apple_subs(client)

        total = []
        for apple_inapp in apple_inapp_with_price:
            total.append(apple_inapp)
        
        for apple_subs in apple_subs_with_price:
            for apple_sub in apple_subs:
                total.append(apple_sub)
        
        # await self.inapp_apple_repository.update_apple_product_with_schedular(db, total)

    async def update_apple_product(self, client: httpx.AsyncClient, request: Request, start_date: date, db: Session):
        """
        Apple 상품 정보 업데이트 (이름, 설명, 가격 등)
        """
        try:
            body = await request.json()
        except Exception:
            raise ValueError("잘못된 JSON 요청")
        
        id=body.get("id")
        category=body.get("category")
        product_name=body.get("product_name")
        price=body.get("price")
        credit=body.get("credit")
        iap_id=body.get("iap_id")

        # 최소 필수값 검증
        required = ["category", "iap_id", "product_name", "price"]
        missing = [f for f in required if body.get(f) is None]
        if missing:
            raise ValueError(f"필수 필드 누락: {', '.join(missing)}")
        if category not in ("single", "subscription"):
            raise ValueError("category는 'single' 혹은 'subscription'이여야 합니다.")
        
        # product = await self.inapp_apple_repository.find_product_by_iap_id(db, iap_id)
        # if not product:
        #     raise ValueError(f"해당 iap_id에 매핑된 상품이 없습니다: {iap_id}")

        # need_name_desc_update = product.product_name != product_name 
        need_name_desc_update = True
        # need_price_update = product.price != price
        need_price_update = True
        try:
            if category == "single":
                if need_name_desc_update:
                    await self.iap_service.update_apple_inapp(client, iap_id, product_name)
                if need_price_update:
                    await self.iap_service.create_apple_inapp_price(client, iap_id, price)
            else:
                if need_name_desc_update:
                    await self.subscription_service.update_apple_subs(client, iap_id, product_name)
                if need_price_update:
                    # product = await inapp_apple_repository.find_product_by_iap_id(db, iap_id)
                    raised = True
                    # 구독 상품의 가격 변경 시, 기존 구독자 가격 유지 여부 -> 인상: False, 유지: True 
                    # if product.price >= price:
                    #     raised = False
                    await self.subscription_service.update_apple_subs_price(client, iap_id, price, raised, start_date)

            # await self.inapp_apple_repository.update_apple_product(db, id, product_name, price, credit)    

        except Exception as e:
            print(f"Apple 상품 업데이트 실패 - iap_id: {iap_id}, error: {str(e)}")
            raise

    # async def delete_apple_product(self, client: httpx.AsyncClient, request: Request, db: Session):
    #     try:
    #         body = await request.json()
    #     except Exception:
    #         raise ValueError("잘못된 JSON 요청")
        
    #     id = body.get("id")
    #     product = await self.inapp_apple_repository.find_product_by_id(db, id)
    #     if not product:
    #         raise ValueError(f"해당 id에 매핑된 상품이 없습니다: {id}")
        
    #     iap_id = product.iap_id
    #     try: 
    #         if product.monthly is None:
    #             await self.iap_service.delete_apple_inapp(client, iap_id)
    #         else:
    #             await self.subscription_service.delete_apple_subs(client, iap_id)
    #         await self.inapp_apple_repository.delete_apple_product(db, id)
    #         return {"success": True, "message": "상품이 완전히 삭제되었습니다."}

    #     except HTTPException as e:
    #         if e.status_code not in (409, 403):
    #             raise

    #         await self.inapp_apple_repository.disable_apple_product(db,id)

    #         return {
    #             "success": True,
    #             "message": "승인된 상품은 Apple에서 삭제할 수 없어 비활성화 처리되었습니다.",
    #             "status": "disabled"
    #         }
        
    #     except Exception as e:
    #         raise HTTPException(500, "상품 처리 중 오류 발생")
        
    def handle_apple_api_error(response: httpx.Response) -> None:
        """
        Apple App Store Connect API의 에러 응답을 FastAPI HTTPException으로 변환
        """

        if response.status_code < 400:
            return 
        
        try:
            error_data = response.json()
            errors = error_data.get("errors", [])

            if not errors:
                raise HTTPException(
                    status_code=response.status_code,
                    detail="Apple API에서 알 수 없는 에러가 발생했습니다."
                )
            
            error = errors[0]
            status = int(error.get("status", response.status_code))
            title = error.get("title", "알 수 없는 오류")
            detail = error.get("detail", title)

            print(status, detail)
            raise HTTPException(status_code=status, detail=detail)
        
        except (ValueError, KeyError, IndexError, TypeError):
            raise HTTPException(
                status_code=response.status_code,
                detail=f"Apple API 응답 처리 실패 ({response.status_code})"
            )