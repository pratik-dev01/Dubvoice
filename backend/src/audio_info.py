import soundfile as sf
import numpy

audio_data, sample_rate = sf.read("../audio.wav")

samples = len(audio_data)
dim = audio_data.ndim

duration = samples/sample_rate

print("Duration in minutes : ", duration/60)