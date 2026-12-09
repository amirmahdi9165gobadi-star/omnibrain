from typing import AsyncIterator

import google.generativeai as genai

from app.providers.base import BaseProvider


class GeminiAdapter(BaseProvider):
    provider_name = "gemini"
    display_name = "Google Gemini"

    def list_models(self) -> list[str]:
        return [
            "gemini-2.0-flash",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
        ]

    async def stream_generate(
        self,
        prompt: str,
        model: str,
        api_key: str,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        genai.configure(api_key=api_key)
        gen_model = genai.GenerativeModel(model_name=model)
        response = await gen_model.generate_content_async(
            prompt,
            generation_config=genai.types.GenerationConfig(temperature=temperature),
            stream=True,
        )
        async for chunk in response:
            text = getattr(chunk, "text", None)
            if text:
                yield text
