from __future__ import annotations

import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6 import QtWidgets

from modules.translation.llm import gemini as gemini_engine
from modules.translation.llm.gemini import GeminiTranslation
from modules.utils.gemini_models import (
    DEFAULT_GEMINI_MODEL,
    GEMINI_LABELS,
    GEMINI_MODELS,
    thinking_config,
)
from modules.utils.translator_utils import MODEL_MAP


class _StubUi:
    @staticmethod
    def tr(text: str) -> str:
        return text


class _StubSettings:
    """Minimal stand-in for SettingsPage as the engine consumes it."""

    def __init__(self, model: str = ""):
        self.ui = _StubUi()
        self._model = model

    def get_llm_settings(self):
        return {'image_input_enabled': False}

    def get_credentials(self, service: str = ""):
        return {'api_key': 'test-key', 'model': self._model}


class _FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload if payload is not None else {
            "candidates": [{"content": {"parts": [{"text": "ok"}]}}]
        }
        self.text = text

    def json(self):
        return self._payload


class GeminiCatalogueTests(unittest.TestCase):
    def test_every_offered_model_resolves_to_an_api_id(self):
        for label, api_id in GEMINI_MODELS:
            with self.subTest(label=label):
                self.assertEqual(MODEL_MAP.get(label), api_id)
                self.assertTrue(api_id.startswith('gemini-'))

    def test_default_is_the_model_that_shipped_before_the_selector(self):
        self.assertEqual(DEFAULT_GEMINI_MODEL, 'Gemini-3.0-Flash')
        self.assertEqual(MODEL_MAP['Gemini-3.0-Flash'], 'gemini-3-flash-preview')

    def test_thinking_block_matches_each_model_family(self):
        # Gemini 3 takes a level, 2.5 takes a budget, 2.0 takes neither.
        self.assertEqual(
            thinking_config('gemini-3-flash-preview'), {'thinkingLevel': 'minimal'}
        )
        self.assertEqual(
            thinking_config('gemini-3-pro-preview'), {'thinkingLevel': 'low'}
        )
        self.assertEqual(thinking_config('gemini-2.5-pro'), {'thinkingBudget': 128})
        self.assertEqual(thinking_config('gemini-2.5-flash'), {'thinkingBudget': 0})
        self.assertEqual(thinking_config('gemini-2.5-flash-lite'), {'thinkingBudget': 0})
        self.assertIsNone(thinking_config('gemini-2.0-flash'))
        self.assertIsNone(thinking_config('gemini-2.0-flash-lite'))


class GeminiEngineSelectionTests(unittest.TestCase):
    def _engine(self, stored_model: str, translator_key: str = 'Gemini-3.0-Flash'):
        engine = GeminiTranslation()
        engine.initialize(_StubSettings(stored_model), 'Japanese', 'Spanish',
                          translator_key)
        return engine

    def test_selected_model_overrides_the_translator_entry(self):
        engine = self._engine('Gemini-2.0-Flash')
        self.assertEqual(engine.model_api_name, 'gemini-2.0-flash')

    def test_unknown_stored_model_falls_back_to_the_translator_entry(self):
        engine = self._engine('Gemini-9.9-Imaginary')
        self.assertEqual(engine.model_api_name, 'gemini-3-flash-preview')

    def test_empty_selection_keeps_previous_behaviour(self):
        engine = self._engine('')
        self.assertEqual(engine.model_api_name, 'gemini-3-flash-preview')

    def test_payload_omits_thinking_block_for_models_that_reject_it(self):
        engine = self._engine('Gemini-2.0-Flash')
        captured = {}

        def fake_post(url, headers=None, json=None, timeout=None):
            captured['url'] = url
            captured['json'] = json
            return _FakeResponse()

        original = gemini_engine.requests.post
        gemini_engine.requests.post = fake_post
        try:
            engine._perform_translation('prompt', 'system', None)
        finally:
            gemini_engine.requests.post = original

        self.assertIn('gemini-2.0-flash:generateContent', captured['url'])
        self.assertNotIn('thinkingConfig', captured['json']['generationConfig'])

    def test_payload_keeps_thinking_level_for_gemini_3(self):
        engine = self._engine('Gemini-3.0-Flash')
        captured = {}

        def fake_post(url, headers=None, json=None, timeout=None):
            captured['json'] = json
            return _FakeResponse()

        original = gemini_engine.requests.post
        gemini_engine.requests.post = fake_post
        try:
            engine._perform_translation('prompt', 'system', None)
        finally:
            gemini_engine.requests.post = original

        self.assertEqual(
            captured['json']['generationConfig']['thinkingConfig'],
            {'thinkingLevel': 'minimal'},
        )

    def test_a_thinking_rejection_is_retried_without_the_block(self):
        engine = self._engine('Gemini-2.5-Pro')
        payloads = []

        def fake_post(url, headers=None, json=None, timeout=None):
            payloads.append(json['generationConfig'].copy())
            if len(payloads) == 1:
                return _FakeResponse(
                    status_code=400,
                    payload={},
                    text='Unknown name "thinkingConfig" at generation_config',
                )
            return _FakeResponse()

        original = gemini_engine.requests.post
        gemini_engine.requests.post = fake_post
        try:
            result = engine._perform_translation('prompt', 'system', None)
        finally:
            gemini_engine.requests.post = original

        self.assertEqual(len(payloads), 2)
        self.assertIn('thinkingConfig', payloads[0])
        self.assertNotIn('thinkingConfig', payloads[1])
        self.assertEqual(result, 'ok')


class GeminiSettingsUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def _settings_page(self):
        from app.ui.settings.settings_page import SettingsPage
        return SettingsPage()

    def test_selector_sits_in_advanced_and_defaults_to_the_shipped_model(self):
        page = self._settings_page()
        combo = page.ui.credential_widgets.get('Google Gemini_model')

        self.assertIsNotNone(combo, 'the Gemini model selector is missing')
        self.assertEqual(combo.currentText(), DEFAULT_GEMINI_MODEL)
        self.assertEqual(
            [combo.itemText(i) for i in range(combo.count())], GEMINI_LABELS
        )

        # It has to live on the Advanced page, beside the Gemini API key.
        credentials_page = page.ui.credentials_page
        self.assertIs(combo.window(), credentials_page.window())
        self.assertIn('Google Gemini_api_key', page.ui.credential_widgets)

    def test_selection_reaches_the_credentials_the_engine_reads(self):
        page = self._settings_page()
        combo = page.ui.credential_widgets['Google Gemini_model']
        combo.setCurrentText('Gemini-2.5-Flash')

        credentials = page.get_credentials('Gemini-3.0-Flash')
        self.assertEqual(credentials['model'], 'Gemini-2.5-Flash')

    def test_switching_model_changes_the_engine_cache_key(self):
        from modules.translation.factory import TranslationFactory

        page = self._settings_page()
        combo = page.ui.credential_widgets['Google Gemini_model']

        combo.setCurrentText('Gemini-3.0-Flash')
        first = TranslationFactory._create_cache_key(
            'Gemini-3.0-Flash', 'Japanese', 'Spanish', page
        )
        combo.setCurrentText('Gemini-2.0-Flash')
        second = TranslationFactory._create_cache_key(
            'Gemini-3.0-Flash', 'Japanese', 'Spanish', page
        )

        self.assertNotEqual(first, second)


if __name__ == '__main__':
    unittest.main()
