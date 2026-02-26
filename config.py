import os
from dotenv import load_dotenv

# Load .env from current directory
load_dotenv()


class Config:
    # DeepSeek 配置
    LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
    LLM_API_KEY = os.getenv("LLM_API_KEY", "")
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
    MAX_RETRIES = 5

    # 清理 API Key
    if LLM_API_KEY:
        LLM_API_KEY = LLM_API_KEY.strip()
        LLM_API_KEY = ''.join(c for c in LLM_API_KEY if ord(c) < 128)

    # 构建完整模型名（DeepSeek 需要 provider 前缀）
    if "deepseek" in LLM_BASE_URL.lower():
        if not LLM_MODEL.startswith("deepseek/"):
            LLM_MODEL = f"deepseek/{LLM_MODEL}"

    @classmethod
    def validate(cls):
        if not cls.LLM_API_KEY or len(cls.LLM_API_KEY) < 10:
            print("⚠️ LLM_API_KEY invalid")
            return False
        if not cls.LLM_MODEL:
            print("⚠️ LLM_MODEL not set")
            return False
        return True

    @classmethod
    def print_config(cls):
        print("=" * 50)
        print("Configuration:")
        print(f"  Model: {cls.LLM_MODEL}")
        print(f"  API Base: {cls.LLM_BASE_URL}")
        print(f"  API Key: {cls.LLM_API_KEY[:8]}...{cls.LLM_API_KEY[-4:] if len(cls.LLM_API_KEY) > 12 else 'INVALID'}")
        print(f"  Max Retries: {cls.MAX_RETRIES}")
        print("=" * 50)
