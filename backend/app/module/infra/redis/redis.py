from typing import Optional
import redis
from app.core.config.redis import redis_client
from app.core.config.redis import r

APPLE_JWT_KEY = "apple:asc:jwt"
APPLE_JWT_TTL_SECONDS = 60 * 17

def save_apple_jwt(jwt: str) -> None:
    """
    Apple JWT를 redis에 저장 (TTL 적용)
    """
    try:
        redis_client.set(
            APPLE_JWT_KEY,
            jwt,
            ex=APPLE_JWT_TTL_SECONDS
        )
    except redis.RedisError as e:
        raise RuntimeError(f"Redis JWT 저장 실패: {str(e)}")


def load_apple_jwt() -> Optional[str]:
    """
    캐시된 Apple JWT 가져오기
    """
    try:
        return redis_client.get(APPLE_JWT_KEY)
    except redis.RedisError:
        print("Redis 읽기 실패")
        return None
        
def delete_apple_jwt() -> None:
    """
    캐시된 Apple JWT 삭제하기
    """
    try:
        redis_client.delete(APPLE_JWT_KEY)
        return
    except redis.RedisError:
        print("Redis 삭제 실패")
        return None