# Camera-based Facial Expression Recognition (FER) for WANEES/ARIA (Raspberry Pi 5, autistic children)

Research date: 2026-12-12. Items marked **UNVERIFIED** come from background knowledge or secondary snippets that I could not confirm against a primary source in this session. Any number without a citation should not be reused.

## Q0. What the current project actually does (read-only code inspection)

### Takeaway
WANEES already has a complete FER pipeline: Haar-cascade face detection, a custom MobileNetV2 6-class classifier (Keras .h5 plus a .tflite export), and a majority-vote smoother. The classifier's held-out test accuracy is only **44.2%**, though, and the UI shows its output to the child as a statement ("I see you might be feeling sad"), logs it to the parent DB, and fires comfort / Calm Zone offers from it.

### Cited Findings (local files, read-only)
- `models/labels.json` has 6 classes: anger, fear, joy, neutral, sadness, surprise. There is no disgust class and no contempt class. — `C:/Users/Seif/Desktop/Grad project Computer app/models/labels.json`
- `models/emotion_model.h5` is about 13.8 MB and `models/emotion_model.tflite` about 2.9 MB. — `models/` directory listing
- `ml_training/train_emotion_model.py`: MobileNetV2 (ImageNet base, frozen first, then the top 20% fine-tuned), 96x96 RGB input, augmentation, class weights, early stopping. `prepare_datasets.py` merges "3 emotion datasets" from zip files in `datasets/`. The code does not name them, so their provenance and licences are unknown. — `ml_training/*.py`
- `ml_training/training_report.json`: `test_accuracy` 0.442, `best_val_accuracy` 0.457, 29 epochs, img_size 96x96. That is well below published FER2013 results (around 71–73%) and far below RAF-DB SOTA (about 90–92%). — `ml_training/training_report.json`
- `vision/emotion_predictor.py`: prefers TFLite through `ai_edge_litert` or `tflite_runtime` (2 threads), falling back to Keras. The only preprocessing is a resize and /255 scaling, with no face alignment and no CLAHE. When no model is loaded it returns `"unavailable"`. It does not fake an emotion, which is good practice. — `vision/emotion_predictor.py`
- `vision/face_detector.py`: OpenCV Haar `haarcascade_frontalface_default` with `equalizeHist`, minSize 40x40. It is frontal-only, so performance drops with head turn. — `vision/face_detector.py`
- `vision/emotion_smoothing.py`: keeps a 5 s window (6 s in the ambient monitor). It drops frames below a confidence threshold (0.60, or 0.55 in the monitor), needs at least 3 samples and at least 55% majority, and applies a 3 s re-emit cooldown. — `vision/emotion_smoothing.py`, `core/emotion_monitor.py`
- `ui/live_camera.py`: shows the label and confidence to the user, and the Wanees face mirrors the detected emotion. Reactions are phrased as assertions to the child, e.g. "I see you might be feeling sad", "It's okay to feel scared". When confidence > 0.65 it calls `db.log_emotion(... source="live_camera")`. Three consecutive "comfort" emotions trigger `comfort_triggered`. — `ui/live_camera.py` lines ~483–540
- `core/emotion_monitor.py`: the ambient background monitor emits `distress_detected` for sustained sad/fear/anger, with a 60 s cooldown before offering Calm Zone. — `core/emotion_monitor.py`
- `vision/vlm_emotion.py`: an optional cloud VLM (Groq Llama-3.2-Vision, then Gemini Flash). It is gated by a parent `cloud_vision_enabled` setting and sends the age but not the name. The prompt asks the model to be "clinical" and to output an emotion with confidence. — `vision/vlm_emotion.py`
- `core/face_input.py`: presence (face visible ≥0.8 s), look-to-listen, and nod/shake gestures from face-box centre oscillation. None of this needs emotion inference. — `core/face_input.py`

### Inferences
- At 44% on 6 classes (chance is about 17%; the majority-class baseline is unknown), the in-house model is not reliable enough to drive child-facing statements or parent logs. Swapping it for a published pretrained model (e.g. HSEmotion enet_b0) would probably raise in-the-wild accuracy substantially. Even so, every child-face study below shows a further drop on children.
- Presence, look-to-listen and head gestures are "detection of readily apparent expressions/movements". That is legally and scientifically much safer than emotion inference (see Q6).

### Gaps
- Which three datasets were merged is unknown (the zip names are not in the code), so the licence status of `emotion_model.h5` cannot be determined.
- No per-class confusion data was read (there is a `confusion_matrix.png`, which I did not inspect).

---

## Q1. Candidate models and their reported accuracies (dataset plus protocol)

### Takeaway
On in-the-wild adult benchmarks, SOTA transformers reach about 92% on RAF-DB and about 63–67% on AffectNet. Small CNNs such as HSEmotion EfficientNet-B0 reach about 61–65% on AffectNet at a fraction of the cost. Benchmark gaps between models (a few points) are much smaller than the domain-shift loss on children's faces (Q3).

### Cited Findings
- **POSTER++** (POSTER V2, Mao et al., 2023): 92.21% RAF-DB, 67.49% AffectNet-7, 63.77% AffectNet-8, with 8.4 GFLOPs and 43.7M params. The original POSTER scored 92.05 / 67.31 / 63.34. — [arXiv 2301.12149](https://arxiv.org/abs/2301.12149). One reproduction counts 58.3M params rather than 43.7M — [arXiv 2311.02910](https://arxiv.org/pdf/2311.02910)
- **DAN** (Distract Your Attention Network, Wen et al.; Biomimetics 2023): 89.70% RAF-DB, 62.09% AffectNet-8, 65.69% AffectNet-7. — [arXiv 2109.07270](https://arxiv.org/pdf/2109.07270); [GitHub yaoing/DAN](https://www.github.com/yaoing/DAN); [MDPI Biomimetics](https://www2.mdpi.com/2313-7673/8/2/199)
- **APViT**: I did not find a source in this session. The RAF-DB figure (about 91.98%) is **UNVERIFIED**.
- **HSEmotion / EmotiEffLib** (Savchenko), from the repo README. Accuracies are AffectNet-8 / AffectNet-7 / AFEW / VGAF, with inference time measured on a Samsung Fold 3 (Snapdragon 888 CPU):
  - mobilenet_7.h5: – / 64.71 / 55.35 / 68.92, 16±5 ms, 14 MB
  - enet_b0_8_best_afew: 60.95 / 64.63 / 59.89 / 66.80, 59±26 ms, 16 MB
  - enet_b0_8_va_mtl: 61.93 / 64.94 / 56.73 / 66.58, 60±32 ms, 16 MB (also outputs valence/arousal)
  - enet_b2_8: 63.03 / 66.29 / 57.78 / 70.23, 191±18 ms, 30 MB
  - Code is Apache-2.0, and the README says there is no restriction on academic or commercial use. The weights have no separate licence statement. It supports PyTorch and ONNX backends (`hsemotion-onnx` on PyPI). — [GitHub sb-ai-lab/EmotiEffLib](https://github.com/sb-ai-lab/EmotiEffLib)
- **trpakov/vit-face-expression** (Hugging Face): a ViT fine-tuned on FER2013 (7 classes). Test accuracy 0.7116, val 0.7113, 85.8M params, Apache-2.0. The model card warns about data bias and generalisation. — [HF model card](https://huggingface.co/trpakov/vit-face-expression)
- **dima806 HF FER models, DeepFace, FER (justinshenk) library**: no primary source was fetched in this session. DeepFace's emotion head and the FER library are both believed to use small CNNs trained on FER2013 at 48x48 grayscale (**UNVERIFIED**). Treat them as baseline-quality only.
- **Child-domain model**: Washington et al. trained a CNN on 39,968 crowdsourced-labelled frames from the GuessWhat autism-therapy game. It scored 66.9% balanced accuracy and 67.4% F1 on the full CAFE set, and 79.1% balanced accuracy on CAFE "Subset A" (≥60% human agreement). The prior best on CAFE was 56%, and that used a merged anger/disgust class. — [arXiv 2012.08678 / JMIR Pediatr Parent 2022](https://arxiv.org/abs/2012.08678); [JMIR](https://pediatrics.jmir.org/2022/2/e26760)
- Results from different papers are reported under different protocols (AffectNet 7- vs 8-class, original publication numbers), so they are not directly comparable. — [FER review arXiv 2606.08612](https://arxiv.org/pdf/2606.08612)

### Inferences
- For a Pi 5 the practical sweet spot is **HSEmotion enet_b0 (ONNX, about 16 MB)** or mobilenet_7. They are within about 2–3 points of the much heavier POSTER++ on AffectNet, and the code licence is permissive. trpakov ViT (86M params, FER2013 only) is heavy and was trained on low-resolution grayscale data. It is not a good fit.
- No adult benchmark accuracy should be quoted as "WANEES accuracy". The relevant figure is accuracy on children, which drops substantially (Q3).

### Gaps
- No primary-source figures were found for APViT, MobileNetV3/EfficientNet-B2 FER variants outside HSEmotion, dima806 models, DeepFace or the FER library.
- The Papers with Code leaderboards were not fetched. The service has largely been sunset or migrated (**UNVERIFIED**).

---

## Q2. Datasets: size, licence/access, imbalance, age bias

### Takeaway
The large in-the-wild datasets (AffectNet, RAF-DB, ExpW) are academic or non-commercial and dominated by adults. Child datasets (CAFE, EmoReact, LIRIS-CSE, NIMH-ChEFS, Dartmouth) are small, mostly posed, and gated for research use. Weights trained on AffectNet or RAF-DB inherit research-only ambiguity.

### Cited Findings
- **AffectNet**: the University of Denver "AffectNet Academic Use License" (v2, 30 Mar 2023) limits use to non-commercial research and education. It requires IRB approval where applicable, restricts storage to the lead researcher's institution, and requires a faculty member to request access (students cannot). Anyone at a for-profit company needs a separate commercial licence. The copy found is on studylib, not the official site, so verify it. — [AffectNet licence copy](https://studylib.net/doc/27680111/affectnet-agreement-v2-30mar2023); [AffectNet paper arXiv 1708.03985](https://arxiv.org/abs/1708.03985)
- AffectNet-trained models show age bias: older neutral faces are predicted as sadness or anger more often. — [arXiv 2507.07638 "Bridging the gap in FER: addressing age bias"](https://arxiv.org/pdf/2507.07638)
- **RAF-DB**: no licence page was found in this session. It is believed to be distributed on request for non-commercial research only (**UNVERIFIED**). Size is about 29.7k images, with about 15k basic-expression images split 12,271 train / 3,068 test (**UNVERIFIED**).
- **FER2013**: 48x48 grayscale, about 35.9k images, 7 classes, very few "disgust" images (**UNVERIFIED**; Kaggle 2013 challenge). Licence terms are unclear.
- **FER+**: Microsoft relabelling of FER2013 by 10 annotators (**UNVERIFIED**).
- **CK+, ExpW, AFEW**: not checked in this session. CK+ is posed lab data with a research-only agreement; ExpW is web-scraped; AFEW consists of movie clips (**UNVERIFIED**).
- **CAFE** (LoBue & Thrasher 2015): 1,192 photographs of children aged 2–8 (M = 5.3 years; range 2.7–8.7) posing 6 emotions plus neutral. Taken by an Ekman-FACS-trained researcher against an off-white background under overhead lighting. Offered "to the scientific community" (research). — [Frontiers in Psychology 2015 / PMC4285011](https://pmc.ncbi.nlm.nih.gov/articles/PMC4285011). Access is through Databrary (**UNVERIFIED** in this session).
- **EmoReact** (Nojavanasghari, Baltrušaitis, Hughes, Morency, ICMI 2016): multimodal videos of children aged 4–14 from the React YouTube channel, with 8 labels including curiosity, uncertainty and frustration. One source says 1,102 videos of 63 children; another gives splits of 432/303/367. No licence statement was found. — [UCF STARS record](https://stars.library.ucf.edu/scopus2015/4246); [TIB record](https://service.tib.eu/ldmservice/dataset/emoreact); [arXiv 1811.00003](https://arxiv.org/pdf/1811.00003)
- **LIRIS-CSE, NIMH-ChEFS, Dartmouth Database of Children's Faces**: searched, but no primary licence or size pages were retrieved. All three are believed to be research-only, request-based sets (**UNVERIFIED**). LIRIS-CSE has spontaneous child expressions; NIMH-ChEFS has posed adolescents; Dartmouth has posed children aged about 6–16 (**UNVERIFIED**).
- FER datasets are adult-dominated. A 2022 split of FER2013 and MMA into adults (≥14) and kids (≤13) found the largest adult–kid differences for fear and neutral. — [Applied Sciences 2022 (DOAJ)](https://doaj.org/article/aee9ae7b8b83487f837d853b83fcbac5); [RITA 2026](https://seer.ufrgs.br/index.php/rita/article/download/144479/98280/692321)

### Inferences
- A product that ships with weights trained on AffectNet or RAF-DB rests on a non-commercial research licence chain. That is acceptable for a graduation prototype but must be re-cleared before any commercial or clinical deployment. EmotiEffLib's Apache-2.0 covers the code, but the AffectNet licence terms may still constrain the weights. This is a legal grey zone and should be flagged.
- Child datasets are almost all posed and small, so they are useful for evaluating WANEES and for head recalibration, not for training from scratch.

### Gaps
- Official licence pages for RAF-DB, FER2013, FER+, CK+, ExpW, AFEW, LIRIS-CSE, NIMH-ChEFS and Dartmouth were not retrieved.

---

## Q3. Lab vs in-the-wild gap; generalisation to children's faces; age bias

### Takeaway
Adult-trained models lose substantial accuracy on children: roughly 0.48–0.66 zero-shot on unseen children in a 2026 five-model audit. They also systematically confuse fear with surprise. Most of this gap can be recovered by recalibrating only the classifier head on a small amount of child data, but that recalibration does not transfer across child datasets.

### Cited Findings
- Hallmen, Kampa & André (arXiv 2610.08279, Oct 2026), "Whose Face Is It Anyway? A Multi-Model Audit of Facial Affect Recognition on Children". The five AffectNet-pretrained models audited were EmoNet, EmotiEffLib, DDAMFN++, OpenFace 3.0 and LibreFace, tested on four child image datasets and two spontaneous child video sets.
  - All five models degrade on children and share a fear→surprise confusion.
  - Open-mouth expressions (AU26 jaw drop) and South-Asian children degrade consistently, and averted gaze carries a smaller penalty.
  - A linear probe on frozen features reaches 0.75–0.91 on unseen children, versus 0.48–0.66 zero-shot (the metric was not named in the abstract).
  - Head-only recalibration adds +0.13 to +0.28 on the two largest child sets, with negligible adult cost, but does not transfer across child datasets.
  - Valence/arousal regression degrades sharply under domain shift.
  - The child data is licence-restricted and not redistributed.
  — [arXiv 2610.08279](https://arxiv.org/abs/2610.08279)
- Wang (arXiv 2611.00045, Oct 2026) studied the age gap at the older end of adulthood, using FACES (171 adults aged 19–80) and models built on ResNet-18, POSTER++ and QCS trained on RAF-DB or AffectNet. Models lost 11.7–15.2 points on older faces, versus 8.6 for humans and 8.3 for a geometry-only classifier. AffectNet models misread older neutral faces as sad or angry 62% of the time. Refitting only the last layer cut the gap to ≤4 points. The paper has no child data. — [arXiv 2611.00045](https://arxiv.org/abs/2611.00045)
- Washington et al.: classifiers that did not train on child data reached about 56% on CAFE. Child-domain training reached 66.9% balanced accuracy. A 2023 follow-up built a lightweight mobile version and reports a possible "data shift" between children's and adults' facial expressions. — [arXiv 2012.08678](https://arxiv.org/abs/2012.08678); [JMIR Formative Research 2023](https://formative.jmir.org/2023/1/e39917)
- Humans show an other-age bias too: children and adults both label most expressions best on adult rather than child faces. — [PLOS One 2022 / PMC9718404](https://pmc.ncbi.nlm.nih.gov/articles/PMC9718404)

### Inferences
- The most useful engineering lever for WANEES is **per-domain head recalibration**: keep a frozen pretrained backbone (e.g. enet_b0 features) and fit a small head on consented, parent-labelled frames of the child. This must be framed as personalisation with parental consent, and evaluation must be per child.
- Fear and surprise outputs should be treated as especially unreliable for children. These are exactly the classes WANEES uses to trigger comfort flows.

### Gaps
- The child-specific accuracy numbers per dataset (CAFE vs LIRIS-CSE etc.) in the 2610.08279 audit were not in the abstract. The full paper should be read.

---

## Q4. Evidence on FER and autistic children specifically

### Takeaway
Autistic people, on average, produce facial expressions that neurotypical observers rate as lower in quality or less accurate (meta-analytic g ≈ −0.48). Part of this difference tracks alexithymia rather than autism per se. Autistic children's expressions are therefore a further domain shift beyond "children". High headline accuracies (95–99%) in ASD-FER papers come from small, curated or non-autism-specific datasets and should not be trusted for deployment.

### Cited Findings
- **"Facial Expression Production in Autism: A Meta-Analysis"** (Trevisan, Hoskyn & Birmingham, *Autism Research* 2018; author list from background knowledge, **verify**). It pooled 67 effect sizes; the summary ASD vs comparison difference was −0.481 (moderate). Autistic expressions were judged lower in quality and less accurate, and the analysis covered children and adults together. — [PubMed 30393953](https://pubmed.ncbi.nlm.nih.gov/30393953/) (figures from the search snippet; the full text could not be fetched)
- **Trevisan, Bowering & Birmingham (2016)**, "Alexithymia, but not autism spectrum disorder, may be related to the production of emotional facial expressions", *Molecular Autism*. Children with and without ASD watched emotional video clips, and their spontaneous expressions were measured. Alexithymic traits, not autism traits, predicted the quantity of expression. Limitation: small lab sample. — [Molecular Autism 10.1186/s13229-016-0108-6](https://link.springer.com/10.1186/s13229-016-0108-6); [PMC5106821](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5106821/)
- **Keating et al. (2026), *Autism Research*** ("Mismatching expressions: spatiotemporal and kinematic differences…"). Facial motion capture recorded 2,448 cued and 2,448 spoken expressions (anger, happiness, sadness) from autistic and matched non-autistic adults. Alexithymia predicted less differentiated angry and happy expressions. Autistic participants raised the upper lip more for sadness, and their smiles were less exaggerated and did not reach the eyes. Production precision predicted recognition accuracy only in non-autistic people. Limitation: adults only, posed or cued. — [Univ. of Birmingham record](https://research.birmingham.ac.uk/en/publications/mismatching-expressions-spatiotemporal-and-kinematic-differences-/); [Oxford Psychology](https://www.psy.ox.ac.uk/publications/publication_modal/2362395)
- Cook/Bird line: "Alexithymia, not autism, predicts poor recognition of emotional facial expressions" (2013). — [PubMed 23528789](https://pubmed.ncbi.nlm.nih.gov/23528789/)
- The recognition side (autistic people reading others' faces): a meta-analysis of 148 studies found a non-selective FER impairment in ASD. — [Development and Psychopathology meta-analysis](https://resolve.cambridge.org/core/journals/development-and-psychopathology/article/impairments-in-facial-affect-recognition-associated-with-autism-spectrum-disorders-a-metaanalysis/B73A8E44B0A7044A7F17E260F8FA70CE). This concerns the child as perceiver, which matters for WANEES's emotion-teaching games, not for camera FER.
- **Washington et al. (2020/2022)**: the GuessWhat data came from children including 21 with parent-reported autism (2,602 emotive frames, in the 2020 JMIR Mental Health study). Child-domain training improved CAFE performance. — [JMIR Mental Health 2020](https://mental.jmir.org/2020/4/e13174/PDF); [arXiv 2012.08678](https://arxiv.org/abs/2012.08678)
- **ASD-FER deep-learning papers report very high accuracy on small datasets**:
  - AutYOLO-ATT (Neural Computing & Applications 2024): YOLOv8 with attention, 6 emotions in autistic children, 97.2% accuracy. — [Springer s00521-024-09966-7](https://link.springer.com/article/10.1007/s00521-024-09966-7)
  - IDenseNet-RCAformer: 98.95%, but tested on general FER datasets rather than autism data. — [PubMed 39600258](https://pubmed.ncbi.nlm.nih.gov/39600258/)
  - A 2025 arXiv paper notes that most studies use neurotypical datasets. — [arXiv 2510.07320](https://arxiv.org/html/2510.07320v1)
  - Several "ASD face" papers classify autism vs not from a Kaggle set of about 2,940 images. That is diagnosis-from-face, not FER. — [Frontiers in Medicine 2025](https://www.frontiersin.org/journals/medicine/articles/10.3389/fmed.2025.1569464/pdf)

### Inferences
- These very high ASD-FER numbers almost certainly reflect small, posed, possibly leaky splits (the same children in train and test). They are not evidence of deployable accuracy. (This is inference; the papers were not audited in full.)
- WANEES must never use face images to infer or screen for autism. The "autism-from-face" literature is scientifically contested and ethically fraught.
- Because alexithymia is common in autism and decouples felt from shown emotion, a "neutral" or "flat" face must never be read as "calm" or "fine". The current UI maps neutral to "Calm 😌 – You look calm and relaxed".

### Gaps
- I found no study measuring camera FER model accuracy on spontaneous expressions of autistic children against self-report or caregiver ground truth. This is the key missing evidence.

---

## Q5. Scientific position: faces do not reliably reveal internal emotion

### Takeaway
Barrett et al. (2019) conclude that facial configurations are neither reliable nor specific indicators of particular emotions across people, situations and cultures. FER outputs should therefore be treated as estimates of a facial configuration (e.g. "smile-like", "brow-lowered"), not of what the child feels.

### Cited Findings
- Barrett, Adolphs, Marsella, Martinez & Pollak (2019), "Emotional Expressions Reconsidered: Challenges to Inferring Emotion From Human Facial Movements", *Psychological Science in the Public Interest* 20(1):1–68.
  - They test the "common view" against reliability, specificity, generalisability and validity, and find that facial movements are "not universally diagnostic of emotional states".
  - People match faces to labels reliably when given label choices, but reliability drops when they must generate the label themselves.
  - Remote-culture studies found "no facial configuration to be specific of a given emotion".
  - They question whether the evidence justifies tech companies trying to "read emotions", and call for multimodal, context-aware research. — [APS summary](https://www.psychologicalscience.org/publications/emotional-expressions-reconsidered-challenges-to-inferring-emotion-from-human-facial-movements.html); [PMC6640856](https://pmc.ncbi.nlm.nih.gov/articles/PMC6640856); [full PDF mirror](https://affective-science.org/wp-content/uploads/2024/04/barrett-et-al-2019-emotional-expressions-reconsidered-challenges-to-inferring-emotion-from-human-facial-movements.pdf)
- Barrett has said that people scowl when angry only about 25% of the time. — [Waisman Center news 2019](https://www.waisman.wisc.edu/2019/07/24/emotion-detection-applications-built-on-outdated-science-report-warns/)
- The authors suggest neutral terms such as "facial configuration" in place of "emotional expression". — [Glasgow eprint](https://eprints.gla.ac.uk/178385)

### Inferences
- WANEES copy should change from "You look sad" or "I see you're feeling sad" to observational, tentative, child-checkable phrasing, e.g. "Your face looks a bit different. How are you feeling? [cards]".
- Parent-dashboard logs should be labelled "camera face-pattern estimate", not "emotion".

### Gaps
- None material. The PMC full text was blocked by a CAPTCHA, but the abstract-level claims were confirmed via APS.

---

## Q6. EU AI Act status of emotion recognition (and the home companion robot)

### Takeaway
Article 5(1)(f) bans emotion inference only in workplaces and education institutions, with a medical/safety exception. A home companion robot used privately by a family is outside that ban, and purely personal, non-professional use is outside the Act's scope. The Act's definition covers inferring emotions from biometric data, while merely detecting a smile, head movement or gaze is not emotion recognition. If WANEES were ever used in a school, autism centre or therapy setting, or sold as a product, the ban, high-risk classification and transparency duties could apply.

### Cited Findings
- Art. 5(1)(f) prohibits "the use of AI systems to infer emotions of a natural person in the areas of workplace and education institutions, except where the use of the AI system is intended to be put in place or into the market for medical or safety reasons". — [AI Act Art. 5](https://artificialintelligenceact.eu/article/5/)
- Recital 18: an emotion recognition system identifies or infers emotions or intentions from biometric data (happiness, sadness, anger, surprise, disgust, embarrassment, excitement, shame, contempt, satisfaction, amusement). It does "not include physical states, such as pain or fatigue". "The mere detection of readily apparent expressions, gestures or movements" (e.g. a smile, a frown, head movements) is not emotion recognition unless used to infer emotions. — [AI Act Recital 18](https://artificialintelligenceact.eu/recital/18/)
- The Commission Guidelines on prohibited practices were published 4 Feb 2025, after the bans applied from 2 Feb 2025. The education ban covers public and private settings (schools, universities, vocational and continuing education). Emotion recognition outside work and education is not prohibited. AI used in purely personal, non-professional contexts is excluded from the Act. — [DLA Piper](https://www.dlapiper.com/en/insights/publications/ai-outlook/2025/european-commission-publishes-guidelines-on-prohibited-ai-practices); [CMS](https://cms.law/en/bgr/legal-updates/eu-commission-issues-guidelines-on-prohibited-ai-practices-part-ii); [artificialintelligenceact.eu overview](https://artificialintelligenceact.eu/prohibited-ai-practices-under-the-ai-act/); [WSGR](https://www.wsgr.com/en/insights/eu-commission-issues-guidelines-on-prohibited-ai-practices-under-eu-ai-act.html)
- Annex III point 1(c) (emotion recognition as high-risk) and Art. 50(3) (deployers must inform exposed persons) are **UNVERIFIED** in this session: the EUR-Lex fetch returned an empty page. Standard reading: non-prohibited emotion recognition systems are high-risk under Annex III 1(c), and Art. 50(3) requires informing people exposed to them.

### Inferences
- **Home use by a family**: not prohibited, and arguably out of scope as personal, non-professional use. If WANEES is marketed as a product, though, the provider is not a "personal user", and high-risk (Annex III) plus transparency obligations would likely attach to the emotion-inference feature. This needs a legal opinion.
- **Autism centre or school deployment**: emotion inference would fall under the Art. 5(1)(f) education ban unless it fits the medical exception, which is narrow and contested. The safest design keeps a "no-emotion-inference mode" in which only presence, gaze and gestures are used, since these fall outside the definition per Recital 18.
- Egypt (the user's locale) is not bound by the EU AI Act, but the Act is the reference standard examiners will likely ask about.

### Gaps
- Exact Annex III and Art. 50 text, and the Commission Guidelines' own paragraphs on "education institutions" vs home use of a school-provided device. That case is unresolved in the sources.

---

## Q7. Real-time performance on Pi 5, robustness and preprocessing

### Takeaway
A CPU-only Pi 5 can run a light face detector plus a 96–224 px CNN classifier at a few to tens of FPS. Because the smoother emits about every 3–6 s, inferring at 2–5 FPS is enough. No published end-to-end Pi 5 FER FPS benchmark was found, so WANEES should measure its own.

### Cited Findings
- **YuNet** (OpenCV Zoo): 6.22 ms at 160x120 on a Raspberry Pi 4B CPU (Cortex-A72); 1.45 ms on an Intel CPU. One user reports Haar can be slightly faster on a Pi and int8 YuNet slower than fp32 there. — [opencv_zoo benchmark README](https://github.com/opencv/opencv_zoo/blob/master/benchmark/README.md); [DEV.to](https://dev.to/kiarina/high-speed-face-detection-and-scale-invariance-with-opencv-yunet-4m7f); [HF opencv/face_detection_yunet](https://huggingface.co/opencv/face_detection_yunet)
- OpenCV's comparison shows YuNet far more robust than Haar to pose and occlusion. — [OpenCV blog: Cascade vs YuNet](https://opencv.org/opencv-face-detection-cascade-classifier-vs-yunet/)
- **MediaPipe Face Landmarker**: outputs 478 3D landmarks, 52 blendshape scores in [0,1] (e.g. `browDownLeft`, `jawOpen`) and an optional 4x4 head-pose matrix. It uses a BlazeFace short-range detector (128x128), a landmark model (256x256) and a blendshape model (1x146x2), in float16. The docs list no latency figures. — [MediaPipe Face Landmarker docs](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker)
- A landmark-based drowsiness pipeline (MediaPipe Face Mesh) reportedly runs at about 30 FPS on the Pi 5 CPU alone. — [Hackster DrowSAFE](https://www.hackster.io/MohamedAliBedair/drowsafe-real-time-driver-drowsiness-detection-system-aeee70)
- A Pi 5 multimodal (YOLOv8n plus face plus emotion) pipeline reports 8–10 FPS for YOLOv8n alone. — [arXiv 2601.11970](https://arxiv.org/abs/2601.11970)
- **HSEmotion** timings are on a Snapdragon 888 phone CPU: mobilenet 16 ms, enet_b0 about 60 ms, enet_b2 about 191 ms. Pi 5 figures are not published. — [EmotiEffLib](https://github.com/sb-ai-lab/EmotiEffLib)
- **Raspberry Pi AI HAT+** comes in 13 TOPS (Hailo-8L) and 26 TOPS (Hailo-8) INT8 versions, and facial landmarking runs on Hailo. No official Hailo emotion model was found. MediaPipe models have been ported to Hailo-8L by a community developer. — [Raspberry Pi AI HAT+ docs](https://raspberrypi.com/documentation/accessories/ai-hat-plus.html); [product page](https://www.raspberrypi.com/products/ai-hat/); [element14 / AlbertaBeef](https://community.element14.com/technologies/ai-machine-learning/b/blog/posts/accelerating-the-mediapipe-models-on-raspberry-pi-5-ai-kit?pifragment-7298=1)
- Child-face robustness: open-mouth expressions and averted gaze degrade performance. — [arXiv 2610.08279](https://arxiv.org/abs/2610.08279)

### Inferences
- Rough Pi 5 estimate, **UNVERIFIED and to be benchmarked**: the Cortex-A76 is about 2–3x a Pi 4, so YuNet would take about 3 ms and enet_b0 ONNX at 224x224 perhaps 30–80 ms with onnxruntime on 4 threads. That gives about 10 FPS end-to-end, which is plenty for a 3–6 s smoother.
- Recommended preprocessing, standard practice but not benchmarked here:
  - YuNet or MediaPipe detection, then 5-point landmark similarity alignment (eyes level), then a crop with margin.
  - Optional CLAHE on the luminance channel only for dim homes. The current code uses global `equalizeHist` for detection only.
  - Gate frames: reject when head yaw/pitch (from the MediaPipe matrix) exceeds about 25–30°, when the face is under about 64 px, or when the frame is blurry. These rules are design suggestions, not sourced numbers.
- Replacing Haar with YuNet would also improve the existing presence and look-to-listen features for children seated off-axis.

### Gaps
- No measured Pi 5 FPS for any FER classifier; no published lighting or angle sensitivity curves for HSEmotion on children.

---

## Q8. Recommended design: models plus ethically sound fusion (evidence-informed synthesis)

### Takeaway
Treat the camera as a weak, optional, tentative signal that only ever prompts a check-in. The child's own self-report (feelings cards or thermometer) and conversation context are the ground truth. Smooth over time, abstain often, never diagnose, never label a child's feeling as fact, and keep a "no-emotion" mode for schools or centres and for parents who opt out.

### Cited Findings (basis)
- Faces are not reliable or specific emotion indicators, and the authors recommend multimodal, contextual approaches. — [APS / Barrett et al. 2019](https://www.psychologicalscience.org/publications/emotional-expressions-reconsidered-challenges-to-inferring-emotion-from-human-facial-movements.html)
- Autistic and alexithymic expressions differ from neurotypical ones. — [Keating et al. 2026](https://research.birmingham.ac.uk/en/publications/mismatching-expressions-spatiotemporal-and-kinematic-differences-/); [Trevisan et al. 2016](https://link.springer.com/10.1186/s13229-016-0108-6)
- Child-face domain shift, and head recalibration helps. — [arXiv 2610.08279](https://arxiv.org/abs/2610.08279); [Washington et al.](https://arxiv.org/abs/2012.08678)
- Detecting readily apparent expressions or gestures without inferring emotion is outside the AI Act definition. — [Recital 18](https://artificialintelligenceact.eu/recital/18/)

### Inferences (recommendations; design proposals, not sourced facts)
1. **Model stack (Pi 5, CPU)**:
   - Detection: YuNet (ONNX, OpenCV ≥4.8) or MediaPipe Face Landmarker, replacing Haar.
   - Classification: HSEmotion `enet_b0_8_va_mtl` or `mobilenet_7` in ONNX at 2–5 Hz, giving class probabilities plus valence/arousal.
   - Alternatively use MediaPipe's 52 blendshapes as interpretable "facial action" features (smile, brow-down, jaw-open). These fit the Recital 18 "readily apparent expression" framing well.
   - Hailo AI HAT+ is optional and not needed at these rates.
2. **Retire the current 44% model**, or keep it only as a training-pipeline demo for the thesis, with the accuracy honestly reported.
3. **Abstain by default**. Emit only when the face is frontal (|yaw| < about 25°), large enough and sharp. The top-class margin should exceed a threshold (e.g. top1 − top2 > 0.2). Valence should be consistent over about 5–10 s, using an EMA or the existing majority vote plus hysteresis. Use a cooldown of at least 60 s for any distress prompt (already present).
4. **Collapse labels** to a coarse, child-appropriate space: "looks smiley", "looks tense or upset-ish", "can't tell". Fear and surprise are unreliable on children (fear→surprise confusion), and neutral must not map to "calm".
5. **Fusion rule**: the camera can only raise a gentle check-in ("I'm wondering how you feel. Want to pick a card?"). It never sets the child's emotion state.
   - The state is set by self-report (feelings cards, a 1–5 thermometer, nod/shake to yes/no via the existing gesture path).
   - Conversation context (keywords, LLM intent) and prosody (pitch/energy from STT audio) are secondary corroboration.
   - A distress flow (Calm Zone) requires either self-report or agreement between at least two independent signals.
6. **Personalise with consent**: parents can label a few short clips per state, which trains a head-only recalibration on frozen embeddings, stored on-device. Evaluate per child. Disable automatically if agreement with self-report stays low (e.g. under 60% over 2 weeks).
7. **Wording and logging**:
   - Avoid "You look sad" or "I see you're scared". Use "Your face changed a bit. Do you want to tell me how you feel?"
   - Parent logs should read "camera estimate (low reliability)" next to the child's own report, never as a measurement.
   - Never present outputs as clinical or diagnostic.
   - Remove "clinical" from the VLM prompt and never use faces for autism screening.
8. **Privacy**: process on-device, never store raw frames by default, keep the cloud VLM opt-in (already gated), show a visible camera-on indicator, give parents a switch for "presence & gestures only" (no emotion), and default to that mode in any school or centre setting (AI Act Art. 5(1)(f)).

### Gaps
- No empirical study was found that validates a multimodal (face + speech + self-report) affect system with autistic children in a home setting. WANEES should present its fusion design as a hypothesis and propose a small consented pilot with caregiver and self-report ground truth.
