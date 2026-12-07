"""Producer loop regression tests.

Edge TTS raises NoAudioReceived for empty input, and a sentence made only of
punctuation ("...") sanitizes to empty. The producer must skip it and keep
reading instead of retrying the same position forever.
"""

import asyncio

from lue import audio, config
from lue.reader import Lue


class FakeTTS:
    initialized = True
    output_format = "mp3"

    def __init__(self):
        self.texts = []

    async def generate_audio_with_timing(self, text, output_path):
        self.texts.append(text)
        with open(output_path, "wb") as handle:
            handle.write(b"fake")
        return None


class FakeReader:
    def __init__(self, chapters, model):
        self.running = True
        self.tts_model = model
        self.audio_queue = asyncio.Queue()
        self.chapters = chapters
        self.chapter_idx = 0
        self.paragraph_idx = 0
        self.sentence_idx = 0

    def _advance_position(self, position, mode="sentence", wrap=True):
        return Lue._advance_position(self, position, mode, wrap)


def test_punctuation_only_sentence_never_reaches_tts(tmp_path, monkeypatch):
    model = FakeTTS()
    reader = FakeReader([["...", "Hola mundo."]], model)
    monkeypatch.setattr(
        config, "AUDIO_BUFFERS", [str(tmp_path / f"buffer_{i}") for i in range(6)]
    )

    async def fake_duration(_path):
        return 1.0

    monkeypatch.setattr(audio, "get_audio_duration", fake_duration)

    async def scenario():
        task = asyncio.create_task(audio._producer_loop(reader))
        item = await asyncio.wait_for(reader.audio_queue.get(), timeout=2)
        reader.running = False
        await asyncio.wait_for(task, timeout=2)
        return item

    item = asyncio.run(scenario())
    assert model.texts == ["Hola mundo."]
    assert item[1:4] == (0, 1, 0)
