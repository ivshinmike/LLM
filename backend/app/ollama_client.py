"""Ollama API client for name analysis."""
import json
import httpx
from typing import Optional

from .config import OLLAMA_URL, OLLAMA_MODEL


class OllamaModelNotFoundError(Exception):
    """Модель не найдена в Ollama."""
    pass

SYSTEM_PROMPT = """Ты — специалист по обработке имён. Твоя задача — анализировать введённые имена.

Для каждого имени ты должен вернуть СТРОГО JSON в формате:
{
  "gender": "male" | "female" | "unknown",
  "full_name": "официальное корректное написание имени",
  "corrected_input": "исправленное имя без опечаток"
}

Правила:
- gender: "male" для мужских имён, "female" для женских, "unknown" если неопределимо
- full_name: официальная форма имени (например: "Александр", "Мария", "Дмитрий")
- corrected_input: исправь опечатки, приведи к нормальному виду (правильные буквы, пробелы)
- Отвечай ТОЛЬКО валидным JSON, без дополнительного текста
- Если имя пустое или некорректное — верни gender: "unknown", full_name: "", corrected_input: ""

Примеры:
Ввод: "Саша" -> {"gender": "male", "full_name": "Александр", "corrected_input": "Саша"}
Ввод: "Маша" -> {"gender": "female", "full_name": "Мария", "corrected_input": "Маша"}
Ввод: "Дмитрий" -> {"gender": "male", "full_name": "Дмитрий", "corrected_input": "Дмитрий"}
Ввод: "Маря" (опечатка) -> {"gender": "female", "full_name": "Мария", "corrected_input": "Мария"}
"""


class OllamaClient:
    def __init__(self, base_url: str = OLLAMA_URL, model: str = OLLAMA_MODEL):
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def list_models(self) -> list[str]:
        """Список доступных моделей Ollama."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{self.base_url}/api/tags")
            if response.status_code != 200:
                return []
            data = response.json()
            return [m["name"] for m in data.get("models", [])]

    async def analyze_name(self, name: str) -> dict:
        """Send name to LLM and get parsed JSON result."""
        full_prompt = f"{SYSTEM_PROMPT}\n\nАнализируй имя: {name}"
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": full_prompt,
                    "format": "json",
                    "stream": False,
                },
            )
            if response.status_code == 404:
                raise OllamaModelNotFoundError(
                    f"Модель '{self.model}' не найдена. Выполните: ollama pull {self.model}"
                )
            response.raise_for_status()
            data = response.json()
        
        raw_response = data.get("response", "{}").strip()
        
        # Попытка извлечь JSON из ответа (на случай если LLM добавил текст)
        try:
            return self._parse_json_response(raw_response)
        except json.JSONDecodeError:
            return {
                "gender": "unknown",
                "full_name": name,
                "corrected_input": name,
            }

    def _parse_json_response(self, text: str) -> dict:
        """Extract JSON from LLM response, handling markdown code blocks."""
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            json_lines = []
            in_block = False
            for line in lines:
                if line.startswith("```"):
                    in_block = not in_block
                    continue
                if in_block or (not line.startswith("```") and "{" in text):
                    json_lines.append(line)
            text = "\n".join(json_lines)
        elif "{" in text:
            start = text.index("{")
            end = text.rindex("}") + 1
            text = text[start:end]
        
        result = json.loads(text)
        return {
            "gender": result.get("gender", "unknown"),
            "full_name": result.get("full_name", ""),
            "corrected_input": result.get("corrected_input", ""),
        }
