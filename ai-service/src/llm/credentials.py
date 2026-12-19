import httpx

from ..config import settings


async def get_job_credential(user_id: str, portfolio_id: str) -> dict:
    if not settings.backend_internal_url or len(settings.ai_service_token) < 32:
        raise RuntimeError("Internal backend URL and AI service token are required")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            f"{settings.backend_internal_url.rstrip('/')}/internal/llm-credential",
            headers={"Authorization": f"Bearer {settings.ai_service_token}"},
            json={"userId": user_id, "portfolioId": portfolio_id},
        )
    if response.status_code == 404:
        raise RuntimeError("Portfolio or API key not found")
    if response.is_error:
        raise RuntimeError(f"Unable to retrieve API credential (HTTP {response.status_code})")
    credential = response.json()
    if credential.get("provider") not in ("openai", "gemini") or not credential.get("apiKey"):
        raise RuntimeError("Backend returned an invalid API credential")
    return credential
