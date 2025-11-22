import os
from langchain_openai import AzureChatOpenAI
from dotenv import load_dotenv

load_dotenv()


def create_azure_llm():
    """
    Expects these env vars:
      AZURE_OPENAI_API_TYPE (optional), AZURE_OPENAI_API_BASE, AZURE_OPENAI_API_KEY, AZURE_OPENAI_API_VERSION,
      AZURE_CHAT_DEPLOYMENT (deployment name)
    """

    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    key = os.getenv("AZURE_OPENAI_API_KEY")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION")

    if not endpoint or not key:
        raise RuntimeError(
            "Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY env vars"
        )

    llm = AzureChatOpenAI(
        azure_deployment=deployment,
        azure_endpoint=endpoint,
        api_version=api_version,
        api_key=key,
        temperature=0.1,
    )
    return llm
