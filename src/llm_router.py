import os
import json
from typing import Type, TypeVar
from dotenv import load_dotenv
from pydantic import BaseModel
from tenacity import retry, stop_after_attempt, wait_exponential
from google import genai
from google.genai import types
from openai import OpenAI

load_dotenv()
T = TypeVar("T", bound=BaseModel)

class LLMRouter:
    """NVIDIA NIM आणि Gemini APIs मध्ये स्मार्ट राउटिंग करणारा राउटर"""

    def __init__(self):
        self.nvidia_client = OpenAI(
            base_url="https://integrate.api.nvidia.com/v1",
            api_key=os.getenv("NVIDIA_API_KEY")
        )
        self.gemini_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=8))
    def generate_structured(
        self,
        role: str,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T]
    ) -> T:
        # Architect साठी Llama-3.3-70B आणि Coding/QA साठी Qwen-2.5-Coder-32B
        nvidia_model = (
            "meta/llama-3.3-70b-instruct"
            if role == "architect"
            else "qwen/qwen2.5-coder-32b-instruct"
        )

        if os.getenv("NVIDIA_API_KEY"):
            try:
                return self._call_nvidia(nvidia_model, system_prompt, user_prompt, response_schema)
            except Exception as e:
                print(f"⚠️ NVIDIA NIM error ({e}), switching to Gemini fallback...")

        return self._call_gemini(system_prompt, user_prompt, response_schema)

    def _call_nvidia(
        self, model_name: str, system_prompt: str, user_prompt: str, response_schema: Type[T]
    ) -> T:
        schema_json = json.dumps(response_schema.model_json_schema(), indent=2)
        strict_system = (
            f"{system_prompt}\n\n"
            f"CRITICAL OUTPUT INSTRUCTION: You must respond ONLY with a valid JSON object "
            f"that strictly matches the following JSON Schema. Do not include markdown fences, "
            f"explanations, or any extra text outside the JSON:\n{schema_json}"
        )
        completion = self.nvidia_client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": strict_system},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=4096,
        )
        raw_text = completion.choices[0].message.content.strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.split("```")[1].removeprefix("json").strip()
        return response_schema.model_validate_json(raw_text)

    def _call_gemini(self, system_prompt: str, user_prompt: str, response_schema: Type[T]) -> T:
        response = self.gemini_client.models.generate_content(
            model="gemini-3-flash-preview",
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                response_schema=response_schema,
                temperature=0.3,
            ),
        )
        return response_schema.model_validate_json(response.text)