from typing import Any
import numpy as np
import requests

from .base import BaseLLMTranslation
from ...utils.translator_utils import MODEL_MAP
from ...utils.gemini_models import (
    DEFAULT_GEMINI_MODEL,
    GEMINI_MODEL_MAP,
    api_name_for,
    thinking_config,
)


class GeminiTranslation(BaseLLMTranslation):
    """Translation engine using Google Gemini models via REST API."""
    
    def __init__(self):
        super().__init__()
        self.model_name = None
        self.api_key = None
        self.api_base_url = "https://generativelanguage.googleapis.com/v1beta/models"
    
    def initialize(self, settings: Any, source_lang: str, target_lang: str, model_name: str, **kwargs) -> None:
        """
        Initialize Gemini translation engine.
        
        Args:
            settings: Settings object with credentials
            source_lang: Source language name
            target_lang: Target language name
            model_name: Gemini model name
        """
        super().initialize(settings, source_lang, target_lang, **kwargs)
        
        self.model_name = model_name
        credentials = settings.get_credentials(settings.ui.tr('Google Gemini'))
        self.api_key = credentials.get('api_key', '')

        # Advanced settings can pin a specific Gemini version for quality
        # comparisons; an empty or unknown value keeps the shipped default.
        selected = (credentials.get('model') or '').strip()
        if selected in GEMINI_MODEL_MAP:
            self.model_name = selected
            self.model_api_name = api_name_for(selected)
        else:
            # Map friendly model name to API model name
            self.model_api_name = MODEL_MAP.get(self.model_name) or api_name_for(
                DEFAULT_GEMINI_MODEL
            )
    
    def _perform_translation(self, user_prompt: str, system_prompt: str, image: np.ndarray) -> str:
        """
        Perform translation using Gemini REST API.
        
        Args:
            user_prompt: The prompt to send to the model
            system_prompt: System instructions for the model
            image: Image data as numpy array
            
        Returns:
            Translated text from the model
        """
        # Create API endpoint URL
        url = f"{self.api_base_url}/{self.model_api_name}:generateContent?key={self.api_key}"
        
        # Setup generation config. The thinking block differs per model
        # family and older families reject it entirely, so it is only added
        # when the selected model actually accepts one.
        generation_config = {
            "temperature": self.temperature,
            "maxOutputTokens": self.max_tokens,
        }
        thinking = thinking_config(self.model_api_name)
        if thinking:
            generation_config["thinkingConfig"] = thinking
        
        # Setup safety settings
        safety_settings = [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
        ]
        
        # Prepare parts for the request
        parts = []
        
        # Add image if needed
        if self.img_as_llm_input and image is not None:
            # Base64 encode the image

            img_b64, mime_type = self.encode_image(image)
            parts.append({
                "inline_data": {
                    "mime_type": mime_type,
                    "data": img_b64
                }
            })
        
        # Add text prompt
        parts.append({"text": user_prompt})
        
        # Create the request payload
        payload = {
            "contents": [{
                "parts": parts
            }],
            "generationConfig": generation_config,
            "safetySettings": safety_settings
        }
        
        # Add system instructions if provided
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        
        # Send request to Gemini API
        headers = {
            "Content-Type": "application/json"
        }
        
        response = requests.post(
            url, 
            headers=headers, 
            json=payload,
            timeout=self.timeout
        )

        # A model that rejects the thinking block still translates fine
        # without it, so retry once rather than failing the whole batch.
        if response.status_code == 400 and "thinking" in response.text.lower():
            payload["generationConfig"].pop("thinkingConfig", None)
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.timeout
            )
        
        # Handle response
        if response.status_code != 200:
            error_msg = f"API request failed with status code {response.status_code}: {response.text}"
            raise Exception(error_msg)
        
        # Extract text from response
        response_data = response.json()
        
        # Extract the generated text from the response
        candidates = response_data.get("candidates", [])
        if not candidates:
            return "No response generated"
        
        content = candidates[0].get("content", {})
        parts = content.get("parts", [])
        
        # Concatenate all text parts
        result = ""
        for part in parts:
            if "text" in part:
                result += part["text"]
        
        return result
