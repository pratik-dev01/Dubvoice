# DubVoice Multi-Model Translation Benchmark Comparison

- **Generated at:** `2026-12-25T07:18:02.315309+00:00`
- **Models compared:** `ollama:qwen2.5:3b`

> **Scoring note:** Models are **never** asked to grade their own translations. Automated columns report objective signals only (success count, latency, Devanagari script, expected English terms retained). Fill in the 1–5 human rubric scores after reading the outputs side by side.

## Model Summary (Objective Metrics + Human Scores)

| Model | Succeeded | Avg Latency | Total Latency | Devanagari | English Terms Retained | Meaning (/5) | Naturalness (/5) | Completeness (/5) | Hinglish (/5) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | 24/24 | 1.14s | 27.46s | 21/24 | 3/29 | _pending_ | _pending_ | _pending_ | _pending_ |

## Side-by-Side Outputs

### `bench_01` (`casual_conversation`)
- **English:** I was about to call you.
- **Expected Hinglish:** मैं बस तुम्हें call करने ही वाला था।
- **Must preserve:** The speaker was on the verge of calling the listener right before this moment.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | मैं तुमसे करके हो रहा था। | 0.913s | missing=call | _/5 | _/5 | _/5 | _/5 |

### `bench_02` (`casual_conversation`)
- **English:** That's not what I meant.
- **Expected Hinglish:** मेरा मतलब वो नहीं था।
- **Must preserve:** Clarifies a misunderstanding about the speaker's intention.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | Aur yeh nahi ab tak samajh aaya tha. | 0.755s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_03` (`casual_conversation`)
- **English:** Let's grab a quick coffee after this meeting.
- **Expected Hinglish:** इस meeting के बाद जल्दी से coffee पीते हैं।
- **Must preserve:** Suggestion to get coffee briefly once the meeting finishes.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | कैफ़े तालिया करेंगे, इही मिट्टी से हटने पर। | 1.129s | missing=meeting,coffee | _/5 | _/5 | _/5 | _/5 |

### `bench_04` (`idioms_and_expressions`)
- **English:** Let's just jump right in.
- **Expected Hinglish:** चलिए सीधे शुरू करते हैं।
- **Must preserve:** Start immediately without wasting time (must NOT translate 'jump' literally as कूदना).

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | जबाब आपके है सभी, अब REST API को निर्माण करना लें | 1.117s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_05` (`idioms_and_expressions`)
- **English:** I didn't see that coming.
- **Expected Hinglish:** मुझे बिल्कुल उम्मीद नहीं थी कि ऐसा होगा।
- **Must preserve:** Expresses complete surprise at an unexpected event (must NOT translate 'see' literally).

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | मैं यहाँ नहीं देखा था कि यह हो सकता है। | 1.087s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_06` (`idioms_and_expressions`)
- **English:** Don't jump to conclusions.
- **Expected Hinglish:** जल्दी से किसी conclusion पर मत पहुँचना।
- **Must preserve:** Warning not to judge or decide before knowing all the facts (must NOT translate 'jump' literally).

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | कल्पना नहीं करने में रोको। | 0.894s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_07` (`idioms_and_expressions`)
- **English:** Something seems off here.
- **Expected Hinglish:** यहाँ कुछ गड़बड़ लग रही है।
- **Must preserve:** Indicates something feels wrong, suspicious, or abnormal.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | कुछ भीमरणीय है यहाँ। | 0.834s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_08` (`questions_and_instructions`)
- **English:** Can you check why the server keeps restarting?
- **Expected Hinglish:** क्या तुम check कर सकते हो कि server बार-बार restart क्यों हो रहा है?
- **Must preserve:** Request to investigate repeated server restarts.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | कैसे जांचें कि सर्वर तोपीली होता रहता? | 0.999s | missing=server,restart | _/5 | _/5 | _/5 | _/5 |

### `bench_09` (`questions_and_instructions`)
- **English:** Click on the settings icon and turn off notifications.
- **Expected Hinglish:** Settings icon पर click करो और notifications off कर दो।
- **Must preserve:** Clear two-step UI instruction to disable notifications.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | फाइसलाइट पर चिपके आइना को चुंबकीय नोटिफिकेशन को मार्बल को दिखाएँ और ये हटाओ. | 1.561s | missing=settings,icon,click,notifications | _/5 | _/5 | _/5 | _/5 |

### `bench_10` (`questions_and_instructions`)
- **English:** Make sure you commit your changes before switching branches.
- **Expected Hinglish:** Branch switch करने से पहले अपने changes commit करना मत भूलना।
- **Must preserve:** Git instruction to save work via commit before changing branch.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | Changes ko update karo tab tak aage badhne se phele hi branch change karne ke liye. | 0.902s | missing=commit | _/5 | _/5 | _/5 | _/5 |

### `bench_11` (`emotional_dialogue`)
- **English:** You have got to be kidding me.
- **Expected Hinglish:** तुम मज़ाक कर रहे हो ना!
- **Must preserve:** Strong disbelief or frustration.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | You have got to be kidding me. | 0.648s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_12` (`emotional_dialogue`)
- **English:** Honestly, I'm really proud of how far we've come.
- **Expected Hinglish:** सच कहूँ तो, मुझे सच में proud feel हो रहा है कि हम कितनी दूर आ गए हैं।
- **Must preserve:** Warm, sincere pride in progress made.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | अच्छा लेकिन, हमारी परवाह कैसे तेजी से आई है! | 1.135s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_13` (`emotional_dialogue`)
- **English:** I'm exhausted, let's wrap this up for today.
- **Expected Hinglish:** मैं बहुत थक गया हूँ, आज के लिए यहीं wrap up करते हैं।
- **Must preserve:** Speaker is tired and wants to finish/stop working for the day.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | मैं बिलक्का हो गया, आज के साथ यह अब रखेंगे. | 1.127s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_14` (`technical_conversations`)
- **English:** We need to upload the file to the server before processing it.
- **Expected Hinglish:** Process करने से पहले हमें file server पर upload करनी होगी।
- **Must preserve:** Upload must happen prior to processing; keep technical terms natural.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | फाइल आर्सेनल करने से पहलूं, मामला प्रोसेस करना होगा. | 1.199s | missing=file,server,upload | _/5 | _/5 | _/5 | _/5 |

### `bench_15` (`technical_conversations`)
- **English:** This doesn't make sense. We need to figure out what went wrong.
- **Expected Hinglish:** यह समझ नहीं आ रहा। हमें पता लगाना होगा कि गड़बड़ कहाँ हुई।
- **Must preserve:** Confusion about an illogical outcome and need to debug the cause.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | यह तर्क नहीं है। किसी से प्राप्ति का विश्लेषण खाली मामले हो रहा है, अतः हमें इसकी गलती का निजी संशोधन करना पड़ेगा। | 2.063s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_16` (`technical_conversations`)
- **English:** We need to get this done before the deadline.
- **Expected Hinglish:** हमें यह काम deadline से पहले पूरा करना होगा।
- **Must preserve:** Urgent obligation to finish the task prior to the deadline.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | काम करना हमें अवधि से पहले ज़रूरी है | 1.047s | missing=deadline | _/5 | _/5 | _/5 | _/5 |

### `bench_17` (`technical_conversations`)
- **English:** If you cache the API response, the page will load way faster.
- **Expected Hinglish:** अगर तुम API response को cache कर लोगे, तो page काफी fast load होगा।
- **Must preserve:** Explains caching improves frontend load speed.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | API का अंतर्जाल पुनरावृत्ती करके, हमें सचिब में भोजन खाना आया जाएगा। | 1.427s | missing=response,cache,page,load | _/5 | _/5 | _/5 | _/5 |

### `bench_18` (`multi_sentence_context`)
- **English:** We'll start with the smallest thing you can sensibly talk about, the Planck
- **Expected Hinglish:** हम उस सबसे छोटी चीज़ से शुरू करेंगे जिसके बारे में बात की जा सकती है — Planck
- **Must preserve:** Preserves 'Planck' as part of 'Planck Length' split across segments using context_after.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | We'll start with the smallest thing you can sensibly talk about, the Planck लंबाई, जो किसी भी अटम से भी छोटा है। | 1.314s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_19` (`multi_sentence_context`)
- **English:** It sounded great in theory, until we tried it on real user data.
- **Expected Hinglish:** Theory में यह बहुत अच्छा लग रहा था, लेकिन जब हमने इसे real user data पर try किया तो बात अलग थी।
- **Must preserve:** Contrast between theoretical success and real-world failure with user data.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | सिस्टम में रिमेयर सुधारना की तरह, यह वास्तव में जैसे डाटा पर लगाए गए थे. | 1.533s | missing=data | _/5 | _/5 | _/5 | _/5 |

### `bench_20` (`phrasal_verbs`)
- **English:** I'll look into it and get back to you.
- **Expected Hinglish:** मैं इसे देखता हूँ और तुम्हें update करता हूँ।
- **Must preserve:** Promise to investigate the issue and follow up later.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | मैं इलिंग करके आपसे पता देता हूँ। | 1.03s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_21` (`phrasal_verbs`)
- **English:** Please bring up that bug during tomorrow's standup.
- **Expected Hinglish:** कृपया कल के standup में उस bug का ज़िक्र करना।
- **Must preserve:** Raise/mention the bug during the meeting (not physically carry it up).

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | कल की स्टाडुम में तो है या गर्भावस्था की ब्लग को आप जोड़ने? | 1.338s | missing=bug,standup | _/5 | _/5 | _/5 | _/5 |

### `bench_22` (`phrasal_verbs`)
- **English:** We ran out of memory halfway through rendering the video.
- **Expected Hinglish:** Video render करते-करते बीच में ही memory खत्म हो गई।
- **Must preserve:** System exhausted RAM before video rendering finished.

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | मालूम होता था कि मेमोリー रिडरिंग वीडियो में आधे समय में खाली हुई। | 1.364s | missing=video,memory,render | _/5 | _/5 | _/5 | _/5 |

### `bench_23` (`ambiguous_expressions`)
- **English:** That's a hard pass for me.
- **Expected Hinglish:** मेरी तरफ़ से तो बिल्कुल ना है।
- **Must preserve:** Strong, definite refusal (must NOT translate 'hard' as कठिन).

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | यह मुझे कठिन पास देना. | 0.808s | terms=ok | _/5 | _/5 | _/5 | _/5 |

### `bench_24` (`ambiguous_expressions`)
- **English:** He pulled off the launch despite every single delay.
- **Expected Hinglish:** हर delay के बावजूद उसने launch कामयाब कर दिखाया।
- **Must preserve:** Succeeded in completing the launch despite obstacles (must NOT translate 'pull off' literally).

| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |
| `ollama:qwen2.5:3b` | उसने इक्सट्रेम समय लांच को परियोजना करके खत्म कर दिया. | 1.233s | missing=launch,delay | _/5 | _/5 | _/5 | _/5 |

## Critical Meaning-Changing Errors

- _Record any hallucinated words, literal idiom translations, reversed meanings, or dropped technical terms per model after reviewing the side-by-side table above._

## Recommendation

- _Select the winning model (or prompt update) once all candidate models have completed and been scored._
