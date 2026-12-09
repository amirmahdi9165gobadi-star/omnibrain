from typing import AsyncIterator

from openai import AsyncOpenAI

from app.providers.base import BaseProvider


class OpenAIAdapter(BaseProvider):
    provider_name = "openai"
    display_name = "OpenAI"

    def list_models(self) -> list[str]:
        return [
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4-turbo",
        ]

    async def stream_generate(
        self,
        prompt: str,
        model: str,
        api_key: str,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        client = AsyncOpenAI(api_key=api_key)
        stream = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            stream=True,
        )
        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
