from langfuse import Langfuse

from retailedge_api.config import Settings


def create_langfuse(settings: Settings) -> Langfuse | None:
    """Return a client, or None when keys are unset. The SDK treats "" as a real key."""
    if not settings.langfuse_enabled:
        return None
    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key.get_secret_value(),
        base_url=settings.langfuse_host,
    )
