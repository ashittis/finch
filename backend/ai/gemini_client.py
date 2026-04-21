import asyncio
import json
import re

from google import genai
from google.genai import types

from config import settings

MAX_RETRIES = 3
RETRY_DELAYS = [2, 5, 10]  # seconds

_client = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _client


def _fix_json(text: str) -> str:
    """Attempt to fix common JSON issues from LLM output."""
    # Remove markdown code blocks
    text = re.sub(r"```json\s*", "", text)
    text = re.sub(r"```\s*", "", text)
    text = text.strip()

    # Try to extract JSON object or array
    for start_char, end_char in [("{", "}"), ("[", "]")]:
        start = text.find(start_char)
        end = text.rfind(end_char)
        if start != -1 and end != -1 and end > start:
            candidate = text[start : end + 1]
            try:
                json.loads(candidate)
                return candidate
            except json.JSONDecodeError:
                # Try fixing trailing commas
                candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
                try:
                    json.loads(candidate)
                    return candidate
                except json.JSONDecodeError:
                    continue
    return text


async def generate_text(
    prompt: str,
    temperature: float = 0.3,
    max_tokens: int = 2048,
    top_p: float = 0.85,
    top_k: int = 20,
) -> str:
    """Generate plain text response from Gemini with retry on 503."""
    client = _get_client()
    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                    top_p=top_p,
                    top_k=top_k,
                ),
            )
            return response.text or ""
        except Exception as e:
            if "503" in str(e) and attempt < MAX_RETRIES - 1:
                await asyncio.sleep(RETRY_DELAYS[attempt])
                continue
            raise


async def generate_text_stream(
    prompt: str,
    temperature: float = 0.3,
    max_tokens: int = 2048,
    top_p: float = 0.85,
    top_k: int = 20,
):
    """Stream text response from Gemini, yielding chunks as they arrive."""
    import asyncio
    client = _get_client()

    def _sync_stream():
        chunks = []
        response = client.models.generate_content_stream(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
                top_p=top_p,
                top_k=top_k,
            ),
        )
        for chunk in response:
            if chunk.text:
                chunks.append(chunk.text)
        return chunks

    loop = asyncio.get_event_loop()
    # Run streaming in executor and yield collected chunks
    # For true streaming, we use a queue-based approach
    queue: asyncio.Queue = asyncio.Queue()

    def _stream_to_queue():
        try:
            response = client.models.generate_content_stream(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                    top_p=top_p,
                    top_k=top_k,
                ),
            )
            for chunk in response:
                if chunk.text:
                    asyncio.run_coroutine_threadsafe(queue.put(chunk.text), loop)
        except Exception as e:
            asyncio.run_coroutine_threadsafe(queue.put(None), loop)
            return
        asyncio.run_coroutine_threadsafe(queue.put(None), loop)

    import threading
    thread = threading.Thread(target=_stream_to_queue, daemon=True)
    thread.start()

    while True:
        chunk = await queue.get()
        if chunk is None:
            break
        yield chunk


async def generate_json(
    prompt: str,
    temperature: float = 0.3,
    max_tokens: int = 4096,
    top_p: float = 0.85,
    top_k: int = 20,
) -> dict | list:
    """Generate JSON response from Gemini with auto-fix parsing and retry on 503."""
    client = _get_client()
    text = "{}"
    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                    top_p=top_p,
                    top_k=top_k,
                    response_mime_type="application/json",
                ),
            )
            text = response.text or "{}"
            break
        except Exception as e:
            if "503" in str(e) and attempt < MAX_RETRIES - 1:
                await asyncio.sleep(RETRY_DELAYS[attempt])
                continue
            raise

    # Multi-strategy parsing
    # Strategy 1: Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Strategy 2: Fix and parse
    fixed = _fix_json(text)
    try:
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    # Strategy 3: Return as wrapped text
    return {"response": text, "parse_error": True}
