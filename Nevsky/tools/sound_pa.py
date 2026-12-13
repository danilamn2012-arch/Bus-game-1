"""Generate Russian bus announcements offline, with a lightly coloured PA tone.

python -m pip install piper-tts==1.9.1 numpy scipy
python tools/sound_pa.py /path/to/ru_RU-denis-medium.onnx

Keep the matching .onnx.json beside the model, with the original file name.
Model and metadata: https://huggingface.co/rhasspy/piper-voices/tree/main/ru/ru_RU/denis/medium
Training data: OHF-Voice, CC0. No TTS model or runtime is needed by the game.
"""
from pathlib import Path
import sys
import numpy as np
from scipy import signal
from piper_tts import PiperVoice, SynthesisConfig
from sound import HZ, band, normalize, room, save

STOPS = [
    "станция метро Невский проспект",
    "станция метро Гостиный двор",
    "Дворец творчества юных",
    "Литейный проспект",
    "станция метро Площадь Восстания",
    "Суворовский проспект",
    "Полтавская улица",
    "Исполкомская улица",
    "площадь Александра Невского. Конечная остановка",
]


def render(model):
    pa = PiperVoice.load(model)
    config = SynthesisConfig(length_scale=1.04, noise_scale=.45, noise_w_scale=.23)
    for index, name in enumerate(STOPS):
        clips = []
        for fragment in pa.synthesize(f"Следующая остановка, {name}.", config):
            sentence = signal.resample_poly(fragment.audio_float_array, HZ, fragment.sample_rate)
            clips.extend((np.zeros(round(HZ * .19)), normalize(sentence)))
        dry = band(np.concatenate([*clips, np.zeros(round(HZ * .44))]), 170, 6600, False)
        # Mild compression and an intelligibility boost, followed by short
        # reflections from window glass and ceiling trim.
        speaker = np.tanh(.33 * (dry + .13 * band(dry, 1400, 3300, False)))
        save(f"stop{index}", room(speaker, .36, .12))


if __name__ == "__main__":
    render(Path(sys.argv[1]))
