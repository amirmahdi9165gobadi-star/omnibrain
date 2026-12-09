import asyncio
import time
from dataclasses import dataclass
from typing import Any, AsyncIterator

from app.providers.registry import registry


@dataclass
class ProviderTarget:
    provider: str
    model: str
    api_key: str


class MultiProviderOrchestrator:
    """Fans out a single prompt across multiple AI providers concurrently."""

    async def stream_comparison(
        self,
        prompt: str,
        targets: list[ProviderTarget],
        temperature: float = 0.7,
    ) -> AsyncIterator[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        active_tasks = len(targets)

        async def _run_target(target: ProviderTarget) -> None:
            start = time.perf_counter()
            chunks: list[str] = []
            try:
                adapter = registry.get(target.provider)
                async for token in adapter.stream_generate(
                    prompt=prompt,
                    model=target.model,
                    api_key=target.api_key,
                    temperature=temperature,
                ):
                    chunks.append(token)
                    await queue.put(
                        {
                            "event": "chunk",
                            "provider": target.provider,
                            "model": target.model,
                            "delta": token,
                        }
                    )
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                full_text = "".join(chunks)
                await queue.put(
                    {
                        "event": "done",
                        "provider": target.provider,
                        "model": target.model,
                        "latency_ms": latency_ms,
                        "token_count": max(1, len(full_text.split())) if full_text else 0,
                        "content": full_text,
                    }
                )
            except Exception as exc:
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                await queue.put(
                    {
                        "event": "error",
                        "provider": target.provider,
                        "model": target.model,
                        "latency_ms": latency_ms,
                        "error": str(exc),
                    }
                )
            finally:
                await queue.put(None)

        tasks = [asyncio.create_task(_run_target(t)) for t in targets]
        finished = 0
        try:
            while finished < active_tasks:
                item = await queue.get()
                if item is None:
                    finished += 1
                else:
                    yield item
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()


orchestrator = MultiProviderOrchestrator()
