# DubVoice Translation Quality Benchmark Report

- **Generated at:** `2026-12-25T07:13:13.336164+00:00`
- **Provider / model used:** `ollama:qwen2.5:3b`
- **Tests executed:** 24 (`24` succeeded, `0` failed)
- **Average latency (ok requests):** 1.14s

> **Scoring note:** The model is **not** asked to grade itself. Automated checks below only verify basic objective signals (non-empty, Devanagari script, expected English terms retained). Fill in the 1–5 human rubric scores after inspecting each output.

## Objective Checks Summary

- **Devanagari script present:** 21/24
- **Expected English terms retained:** 3/29

## Scoring Rubric (1–5, Human Evaluation)

- **Meaning Preservation (1–5):** Does it convey the exact intent without hallucinations or reversals?
- **Naturalness (1–5):** Does it sound like natural spoken Hinglish rather than robotic textbook Hindi?
- **Completeness (1–5):** Is any important detail dropped or duplicated?
- **Hinglish Suitability (1–5):** Are common English/technical terms kept naturally in English?

## Individual Sentence Results

| ID | Category | English | Expected Hinglish | Actual Output | Checks | Meaning | Naturalness | Completeness | Hinglish |
| --- | --- | --- | --- | --- | --- | :---: | :---: | :---: | :---: |
| `bench_01` | `casual_conversation` | I was about to call you. | मैं बस तुम्हें call करने ही वाला था। | मैं तुमसे करके हो रहा था। | devanagari=yes; missing=call; 0.913s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_02` | `casual_conversation` | That's not what I meant. | मेरा मतलब वो नहीं था। | Aur yeh nahi ab tak samajh aaya tha. | devanagari=no; terms=ok; 0.755s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_03` | `casual_conversation` | Let's grab a quick coffee after this meeting. | इस meeting के बाद जल्दी से coffee पीते हैं। | कैफ़े तालिया करेंगे, इही मिट्टी से हटने पर। | devanagari=yes; missing=meeting,coffee; 1.129s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_04` | `idioms_and_expressions` | Let's just jump right in. | चलिए सीधे शुरू करते हैं। | जबाब आपके है सभी, अब REST API को निर्माण करना लें | devanagari=yes; terms=ok; 1.117s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_05` | `idioms_and_expressions` | I didn't see that coming. | मुझे बिल्कुल उम्मीद नहीं थी कि ऐसा होगा। | मैं यहाँ नहीं देखा था कि यह हो सकता है। | devanagari=yes; terms=ok; 1.087s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_06` | `idioms_and_expressions` | Don't jump to conclusions. | जल्दी से किसी conclusion पर मत पहुँचना। | कल्पना नहीं करने में रोको। | devanagari=yes; terms=ok; 0.894s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_07` | `idioms_and_expressions` | Something seems off here. | यहाँ कुछ गड़बड़ लग रही है। | कुछ भीमरणीय है यहाँ। | devanagari=yes; terms=ok; 0.834s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_08` | `questions_and_instructions` | Can you check why the server keeps restarting? | क्या तुम check कर सकते हो कि server बार-बार restart क्यों हो रहा है? | कैसे जांचें कि सर्वर तोपीली होता रहता? | devanagari=yes; missing=server,restart; 0.999s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_09` | `questions_and_instructions` | Click on the settings icon and turn off notifications. | Settings icon पर click करो और notifications off कर दो। | फाइसलाइट पर चिपके आइना को चुंबकीय नोटिफिकेशन को मार्बल को दिखाएँ और ये हटाओ. | devanagari=yes; missing=settings,icon,click,notifications; 1.561s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_10` | `questions_and_instructions` | Make sure you commit your changes before switching branches. | Branch switch करने से पहले अपने changes commit करना मत भूलना। | Changes ko update karo tab tak aage badhne se phele hi branch change karne ke liye. | devanagari=no; missing=commit; 0.902s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_11` | `emotional_dialogue` | You have got to be kidding me. | तुम मज़ाक कर रहे हो ना! | You have got to be kidding me. | devanagari=no; terms=ok; 0.648s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_12` | `emotional_dialogue` | Honestly, I'm really proud of how far we've come. | सच कहूँ तो, मुझे सच में proud feel हो रहा है कि हम कितनी दूर आ गए हैं। | अच्छा लेकिन, हमारी परवाह कैसे तेजी से आई है! | devanagari=yes; terms=ok; 1.135s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_13` | `emotional_dialogue` | I'm exhausted, let's wrap this up for today. | मैं बहुत थक गया हूँ, आज के लिए यहीं wrap up करते हैं। | मैं बिलक्का हो गया, आज के साथ यह अब रखेंगे. | devanagari=yes; terms=ok; 1.127s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_14` | `technical_conversations` | We need to upload the file to the server before processing it. | Process करने से पहले हमें file server पर upload करनी होगी। | फाइल आर्सेनल करने से पहलूं, मामला प्रोसेस करना होगा. | devanagari=yes; missing=file,server,upload; 1.199s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_15` | `technical_conversations` | This doesn't make sense. We need to figure out what went wrong. | यह समझ नहीं आ रहा। हमें पता लगाना होगा कि गड़बड़ कहाँ हुई। | यह तर्क नहीं है। किसी से प्राप्ति का विश्लेषण खाली मामले हो रहा है, अतः हमें इसकी गलती का निजी संशोधन करना पड़ेगा। | devanagari=yes; terms=ok; 2.063s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_16` | `technical_conversations` | We need to get this done before the deadline. | हमें यह काम deadline से पहले पूरा करना होगा। | काम करना हमें अवधि से पहले ज़रूरी है | devanagari=yes; missing=deadline; 1.047s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_17` | `technical_conversations` | If you cache the API response, the page will load way faster. | अगर तुम API response को cache कर लोगे, तो page काफी fast load होगा। | API का अंतर्जाल पुनरावृत्ती करके, हमें सचिब में भोजन खाना आया जाएगा। | devanagari=yes; missing=response,cache,page,load; 1.427s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_18` | `multi_sentence_context` | We'll start with the smallest thing you can sensibly talk about, the Planck | हम उस सबसे छोटी चीज़ से शुरू करेंगे जिसके बारे में बात की जा सकती है — Planck | We'll start with the smallest thing you can sensibly talk about, the Planck लंबाई, जो किसी भी अटम से भी छोटा है। | devanagari=yes; terms=ok; 1.314s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_19` | `multi_sentence_context` | It sounded great in theory, until we tried it on real user data. | Theory में यह बहुत अच्छा लग रहा था, लेकिन जब हमने इसे real user data पर try किया तो बात अलग थी। | सिस्टम में रिमेयर सुधारना की तरह, यह वास्तव में जैसे डाटा पर लगाए गए थे. | devanagari=yes; missing=data; 1.533s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_20` | `phrasal_verbs` | I'll look into it and get back to you. | मैं इसे देखता हूँ और तुम्हें update करता हूँ। | मैं इलिंग करके आपसे पता देता हूँ। | devanagari=yes; terms=ok; 1.03s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_21` | `phrasal_verbs` | Please bring up that bug during tomorrow's standup. | कृपया कल के standup में उस bug का ज़िक्र करना। | कल की स्टाडुम में तो है या गर्भावस्था की ब्लग को आप जोड़ने? | devanagari=yes; missing=bug,standup; 1.338s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_22` | `phrasal_verbs` | We ran out of memory halfway through rendering the video. | Video render करते-करते बीच में ही memory खत्म हो गई। | मालूम होता था कि मेमोリー रिडरिंग वीडियो में आधे समय में खाली हुई। | devanagari=yes; missing=video,memory,render; 1.364s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_23` | `ambiguous_expressions` | That's a hard pass for me. | मेरी तरफ़ से तो बिल्कुल ना है। | यह मुझे कठिन पास देना. | devanagari=yes; terms=ok; 0.808s | _ /5 | _ /5 | _ /5 | _ /5 |
| `bench_24` | `ambiguous_expressions` | He pulled off the launch despite every single delay. | हर delay के बावजूद उसने launch कामयाब कर दिखाया। | उसने इक्सट्रेम समय लांच को परियोजना करके खत्म कर दिया. | devanagari=yes; missing=launch,delay; 1.233s | _ /5 | _ /5 | _ /5 | _ /5 |

## Summary Scores (Fill After Human Review)

| Metric | Average (1–5) |
| --- | :---: |
| Meaning Preservation | _pending_ |
| Naturalness | _pending_ |
| Completeness | _pending_ |
| Hinglish Suitability | _pending_ |
| **Overall Average** | _pending_ |

## Critical Meaning-Changing Errors & Patterns

- _Document any meaning reversals, literal idiom translations, or dropped terms found during human review._

## Recommendation

- **Status:** _Pending human evaluation of live model outputs._
- Decide between: **(a) Keep `qwen2.5:3b`**, **(b) Improve the Hinglish prompt / context window**, or **(c) Test a stronger model (e.g., `qwen2.5:7b` or opt-in `gemini`)**.
