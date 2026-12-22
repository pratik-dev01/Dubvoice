1\. **Audio Processing — Done**

- Extract audio from videos using FFmpeg.
- Read and analyse audio using SoundFile and NumPy.
- Calculate sample rate, channels and duration.

2\. **Speech Recognition — Next**

- Use Whisper to convert spoken English into text.
- Detect the spoken language.
- Generate transcript segments with timestamps.

3\. **Translation — Pending**

- Translate the English transcript into Hindi.
- Preserve the original meaning and context.
- Organise translated text into corresponding segments.

4\. **Speech Generation — Pending**

- Use a Text-to-Speech (TTS) model to convert Hindi text into speech.
- Generate Hindi audio for each segment.
- Maintain a consistent voice throughout the video.

5\. **Audio Synchronization — Pending**

- Match generated Hindi speech with the original video timeline.
- Adjust speech duration, pauses and timing.
- Mix generated speech with background audio where appropriate.

6\. **Video Rendering — Pending**

- Combine the original video with generated Hindi audio using FFmpeg.
- Preserve video quality and resolution.
- Export the final dubbed MP4.

7\. **Backend API — Pending**

- Build the backend using FastAPI.
- Create APIs for video uploads and language selection.
- Handle dubbing requests and return processing results.

8\. **Database + Workers — Pending**

- Use PostgreSQL to store users, videos and job statuses.
- Introduce Redis and background workers for lengthy processing tasks.
- Handle multiple video-processing requests efficiently.

9\. **Frontend — Pending**

- Build the user interface using Next.js.
- Add video upload and language selection.
- Show processing progress and video previews.
- Allow users to download dubbed videos.

10\. **Deployment — Pending**

- Deploy the frontend and backend.
- Configure cloud storage and processing infrastructure.
- Add authentication, security, logging and error handling.
- Make DubVoice accessible as a production application.

Structure explain where is what ?

1. ffmpeg is tool used to convert the video downloaded inside the backend input.mp4 into a audio form save as audio.wav
2. Inside backed in the audio_info.py soundfile library is used to extrach the audio parameters from the audio.wav ouput file convert into numerical representation 
3. faster whisper is python library is used to convert the video into text and use to dectect the lanuage in the backed we added new python file name transcribe.py which contains 2 functions that is 
   1. load_model() use to load the whisper model
   2. transcribe_audio() takes path to audio.wav and the model to detech the lanugage and details
   3. added the error handling in it 
   4. and the result of transcription is store inside the backed transcription.json 
5. translation
   1. a transcript_loader file inside the backend that validates   the trancription using the valueerror and 
   2. translate file 
      1. contains model helsinki-nlp used to translate lanuage from english to hindi uses 
         1. seq2seq neural architecure data transefer in tokens sequentially
         2. hostd on hugging face which is like github of such models publish by researchs and company to use 
      2. library 
         1. pytorch library a deep learning framework to perform the maths like tensor calcuation and gradient in network
         2.  transformer handles the text translate from input to ouptut by passing to model 
   3. we test the result and store the ouput inside the translated_transcript.json inside the backend
6. tts text to audio 
   1. edge-tts already present in venv to convert text into audio
   2. 