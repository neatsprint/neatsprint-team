from neatsprint_lib.settings import ServiceSettings


class Settings(ServiceSettings):
    service_name: str = "team"
    api_prefix: str = "teams"
    bootstrap_token: str | None = None
    service_token: str | None = None
    iam_internal_url: str = "http://neatsprint-iam:8000"
    # AI retrieval index (P3-T05). Best effort: failures never fail the write.
    ai_index_enabled: bool = True
    ai_internal_url: str = "http://neatsprint-ai:8000"
    ai_index_timeout_seconds: float = 3.0
    outbox_enabled: bool = True
    outbox_stream: str = "neatsprint.events"


settings = Settings()
