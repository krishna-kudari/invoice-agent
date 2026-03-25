from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # WhatsApp
    whatsapp_phone_number_id: str = ""
    whatsapp_access_token: str = ""
    whatsapp_verify_token: str = "invoice_agent_verify"

    # AI
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # GST
    gst_api_base_url: str = "https://api.gst.gov.in/commonapi/v1.1"

    # Seller defaults
    seller_gstin: str = ""
    seller_name: str = ""
    seller_address: str = ""
    seller_phone: str = ""
    invoice_prefix: str = "INV"


settings = Settings()
