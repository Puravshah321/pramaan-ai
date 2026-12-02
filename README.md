# Pramaan AI

**A local-first benchmarking and reliability tool that measures accuracy, speed, and memory for document question-answering systems on consumer laptops.**

*A word-for-word presentation script is in [SCRIPT.md](SCRIPT.md).*

> ### At a Glance (5 Verified Findings from 30-Question Runs)
> 1. **Best Overall Accuracy:** **0.451 F1** (96.7% retrieval recall, 1.36 seconds median latency) using the MiniLM embedding model and the 0.5 billion parameter Qwen model with 4-bit quantization on MS MARCO (**30 questions**).
> 2. **Fastest Setup:** **522 milliseconds** median latency (26.8 tokens per second, 0.148 F1) by retrieving only the single best passage on SQuAD v2 (**30 questions**).
> 3. **Quantization Trade-Off:** 4-bit compression shrinks the 0.5 billion parameter model from 644 MB to 469 MB on disk (27.3% smaller), while 8-bit precision improves SQuAD v2 accuracy from **0.107 to 0.141 F1** (**30 questions per setup**).
> 4. **Larger Language Model Gain:** Stepping up from the 0.5 billion to the 1.5 billion parameter model increases SQuAD v2 F1 by **73%** (from **0.107 to 0.185 F1**) while adding only **577 milliseconds** of median latency (**30 questions per model**).
> 5. **Reliability Checker:** Trained on **523 evaluated answers**, separating correct from wrong answers at **0.776 AUROC** (0.611 on held-out validation).

---

## Table of Contents

- **Part 1: The Project Explained**
  - [1. The Problem](#1-the-problem)
  - [2. Our Solution: Pramaan AI](#2-our-solution-pramaan-ai)
  - [3. How the System Works](#3-how-the-system-works)
  - [Web Interface Walkthrough (All 7 Pages)](#web-interface-walkthrough-all-7-pages)
  - [4. How We Tested](#4-how-we-tested)
  - [5. The Experiments (1 to 7)](#5-the-experiments)
  - [6. All Configurations Compared](#6-all-configurations-compared)
  - [7. Quantization Explained](#7-quantization-explained)
  - [8. Problems We Faced and How We Solved Them](#8-problems-we-faced-and-how-we-solved-them)
  - [9. Conclusion](#9-conclusion)
- **Part 2: [Technical Appendix](#technical-appendix)**

---

# Part 1: The Project Explained

## 1. The Problem

When people build an AI assistant to answer questions about private documents, they usually use a pattern called **Retrieval-Augmented Generation**, or **RAG**. You can think of RAG like an **open-book exam**. Instead of forcing a student to memorize an entire textbook beforehand, you give the student the book, a highlighter to find the relevant pages, and a pen to write the answer. In software, the highlighter is a search step that pulls relevant paragraphs from your files, and the student is a language model that reads those paragraphs and writes a clear answer.

Even though this idea sounds simple, building a fast and accurate RAG system on a student laptop with a 6 gigabyte graphics card and no paid cloud APIs is surprisingly hard. Every engineer has to pick five settings at once: how many words go into each text chunk, how many chunks to hand to the model, which embedding model converts text into search numbers, how large the language model should be, and whether to compress that model with 4-bit or 8-bit quantization. Changing any single choice changes accuracy, speed, and memory at the same time.

If you guess these settings blindly, the pipeline breaks silently. For example, in our 30-question TriviaQA baseline, splitting long Wikipedia articles into 256-word chunks caused the search step to miss the answer passage 93 percent of the time, dropping final accuracy to 0.066 F1. By contrast, on MS MARCO with the right setup, the search step found the exact Bureau of Labor Statistics paragraph for *"how much do bartenders make"* and the model answered accurately with 0.529 F1.

![Before and After Retrieval](docs/figures/fig_02_before_after_retrieval.png)
*Figure 1: Contrast between a retrieval miss on TriviaQA and an accurate grounded hit on MS MARCO. Takeaway: If search misses the passage, even a strong language model cannot answer from the document.*

**Problem Statement:** Developers building local RAG systems on consumer hardware lack an evidence-based way to choose chunking, retrieval, model size, and quantization settings without guesswork or paid cloud APIs.

**Our Three Objectives:**
1. Run repeatable local benchmarks across multiple public datasets on a 6 gigabyte laptop GPU.
2. Measure real trade-offs between answer accuracy, response speed, and memory footprint.
3. Train a reliability checker that warns users when an answer is likely wrong or ungrounded.

---

## 2. Our Solution: Pramaan AI

Pramaan AI (from the Sanskrit word for *proof* or *evidence*) is a self-contained benchmarking lab that runs completely on your own machine. Instead of guessing which settings work best, you pick a dataset, choose which factors to vary, and watch the system evaluate real questions one by one. For every configuration, it records four things: answer accuracy, response latency, memory usage, and answer reliability.

| Term | Plain-English Meaning |
|:---|:---|
| **RAG** | Answering questions by searching your documents for relevant paragraphs first, then asking an AI model to read them. |
| **Embedding** | Turning a sentence or paragraph into a list of numbers so a computer can search by meaning rather than exact words. |
| **Chunk** | A small piece of a longer document (such as 256 or 512 words) created so search can pinpoint the exact right section. |
| **Top-K** | The number of best-matching chunks handed to the language model for each question (for example, top 3 chunks). |
| **Quantization** | Shrinking a model's weights from 16-bit numbers to 8-bit or 4-bit numbers so it fits in smaller memory and runs faster. |
| **F1 Score** | Word-overlap score from 0 to 1 comparing the generated answer to the correct answer, giving partial credit. |
| **Exact Match** | Strict 0 or 1 score checking whether the model's answer matches the reference answer word for word. |
| **Recall@K** | Whether the correct answer actually appears inside the top K retrieved chunks (1 = found, 0 = missed). |
| **Latency** | How long the system takes to answer a question; median latency (p50) is the typical wait time for half the questions. |
| **Hallucination** | When a language model writes a confident-sounding answer that is wrong or not supported by the retrieved text. |

---

## 3. How the System Works

To see how every piece fits together, let us follow one real question from our 30-question MS MARCO run: **"how much do bartenders make"**.

First, the system splits all documents in the dataset into 256-word chunks with a 32-word overlap so sentences are never cut cleanly in half. Next, the embedding model turns both the chunks and the question into 384-number vectors—a step that took **67.6 milliseconds** for this query. Third, cosine similarity search compares the question vector against all chunk vectors in **0.17 milliseconds** and picks the top 3 chunks. The first retrieved chunk reads: *"According to the Bureau of Labor Statistics, the average hourly wage for a bartender is $10.36, and the average yearly take-home is $21,550."*

Fourth, the 0.5 billion parameter Qwen model (with 4-bit quantization) reads those 3 chunks and generates a 36-token answer in **4,315.6 milliseconds**: *"According to the context provided, bartenders make an average hourly wage of $10.36 and an average yearly take-home pay of $21,550."* Finally, the scorer compares this to the reference answer (*"$21,550 per year | The average hourly wage for a bartender is $10.36 and the average yearly take-home is $21,550."*) and records **Recall@3 = 1.0**, **F1 = 0.529**, and **Exact Match = 0.0** (because the model wrote a full polite sentence instead of just the number).

![Architecture for proposed local RAG](docs/images/architecture-local-rag.png)

Across all 523 evaluated answers in our database, embedding takes an average of **128.3 milliseconds**, vector search takes **0.09 milliseconds**, and language model generation takes **2,034.6 milliseconds**—meaning generation accounts for **94.1 percent** of total wait time.

![Request Time Breakdown](docs/figures/fig_04_time_breakdown.png)
*Figure 2: Average time spent per stage across 523 evaluated answers. Takeaway: Language model generation dominates 94.1% of total latency.*

The web interface has seven pages—**Home**, **Guide**, **Models**, **Benchmark**, **Results**, **Recommend**, and **Try It**—walked through in detail below.

---

## Web Interface Walkthrough (All 7 Pages)

Pramaan AI's frontend is a 7-page React application (`frontend/src/pages/`) running locally against the FastAPI backend. The top navigation bar stays pinned across all pages and displays the **Local mode** indicator, the currently active **Embedding / Language Model** pair, and a **?** button to reopen the 4-step guided tour or help drawer.

### 1. Home (`/`) — Overview, Live Evidence & Quick Setup
The **Home** page is the entry point for the platform. It summarizes what Pramaan AI does, shows live database activity, and lets you switch active models without leaving the landing page.
- **Hero & Live Evidence Card:** Features direct action buttons (**Try it with your document** → `/try-it`, **Run a benchmark** → `/benchmark`) alongside a live evidence card showing a real retrieved chunk, question, generated answer, reliability score badge (e.g., `Uncertain (45%)`), and grounding reasons.
- **Live Database Counters:** Displays real-time totals for documents indexed, questions answered, setups measured, and API calls made.
- **Workflow Summary & Active Setup Switcher:** Breaks the workflow into four steps (**Pick → Measure → Compare → Trust**) and includes an inline **Change Active Setup** panel to swap the active embedding and language models.

![Home Page](docs/images/home-desktop.png)
*Home page: Hero with live retrieved-evidence preview card, active model indicator, and real-time database counters.*

---

### 2. Guide (`/guide`) — Architecture, Parameters & Glossary
The **Guide** page is a built-in, plain-English reference for understanding how the local RAG pipeline works and how every metric is computed.
- **1. What is RAG?:** An interactive 5-stage flow diagram (`User Query → Dense Embedder → Vector Index (FAISS / Top-K) → Language Model → Answer`).
- **2. What each setting does:** Explains `Chunk size` (128–1024 words), `Retrieval Top-K` (1–10), quantization, and model size trade-offs.
- **3. Understanding answer reliability:** Explains how the Logistic Regression detector separates grounded answers from likely hallucinations.
- **4. What was really measured & 5. Technical glossary:** Documents metric provenance and provides a searchable glossary of RAG and benchmarking terms.

![Guide Page](docs/images/guide-desktop.png)
*Guide page: Visual 5-stage RAG pipeline diagram, parameter explanations, reliability overview, and searchable glossary.*

---

### 3. Models (`/models`) — Local GGUF Storage, Testing & Dataset Manager
The **Models** page manages everything stored on disk—both local GGUF model weights and ingested evaluation datasets.
- **Active Models & Storage:** Shows the currently loaded Embedding Model and Language Model with `Ready (local GGUF)` status, parameter count, estimated RAM, license, **Test Active Model** button, and **Save Setup** button.
- **Offline Model Storage:** Lists all GGUF files in `data/models/` with model type (`Language` / `Embedding`), quantization (`Q4_K_M`, `Q8_0`, etc.), exact disk size, estimated RAM fit, readiness status, and `+ Compare` / download actions, alongside free disk space.
- **Compare Models & Dataset Manager:** Lets you compare candidate Hugging Face models side by side, ingest public datasets into SQLite, preview rows, or upload custom documents.

![Models Page](docs/images/models-desktop.png)
*Models page: Active pipeline setup, local GGUF disk inventory with quantization and RAM fit, and model/dataset management.*

---

### 4. Benchmark (`/benchmark`) — Controlled Sweeps & Past Runs
The **Benchmark** page is where you configure and launch repeatable local evaluation runs.
- **Active Dataset Banner:** Displays the currently selected SQLite dataset (with question count) and a **Change / Import Dataset** link to `/models`.
- **Step 1 — Choose benchmark scope:** Offers three modes: **Quick** (1 config · 20 questions), **Balanced** (4 configs · 50 questions), and **Custom** (factorial sweep across chunk size, Top-K, embedder, LLM, and quantization), plus **Advanced options** for question count and hardware memory limit.
- **Step 2 & 3 — Check cost & run:** Calculates total configurations, total model calls, estimated runtime, and memory fit against your hardware budget before you click **Start benchmark run**.
- **Past runs:** Tracks all historical and active runs with status badges, timestamps, and invalid/contaminated run flags.

![Benchmark Page](docs/images/benchmark-desktop.png)
*Benchmark page: Active dataset banner, Quick/Balanced/Custom sweep selector, pre-run cost and memory estimator, and run launcher.*

---

### 5. Results (`/results`) — Pareto Frontier, Factor Effects & Reliability Lab
The **Results** page analyzes all completed benchmark runs stored in SQLite across three dedicated views.
- **Global Controls & Pareto Frontier Analysis:** Includes toggles to **Aggregate repeats** and **Show invalid runs**, plus an interactive scatter plot with selectable X/Y axes (e.g., `Latency p50 (ms)` vs. `F1 Accuracy`) that highlights Pareto-optimal configurations in orange.
- **Tab 1 — Measured Configurations:** A filterable, sortable **Configuration Performance Table** comparing Dataset, Model, Embedder, Configuration, Repeats, F1 Score, Exact Match, Latency p50, and Peak Memory.

![Results Page — Pareto Frontier & Configurations Table](docs/images/results-desktop.png)
*Results page (Measured Configurations tab): Interactive Pareto frontier scatter plot and filterable configuration performance table.*

- **Tab 2 — Single-Factor Effects:** Computes paired marginal deltas by holding all other variables constant, isolating the causal impact of Chunk Size (`512 vs 256`), Top-K (`k=3 vs k=1`), Quantization (`Q8_0 vs Q4_K_M`), Model Size, and Embedder.

![Results Page — Single-Factor Effects](docs/images/results-factors-desktop.png)
*Results page (Single-Factor Effects tab): Paired marginal deltas isolating the effect of each pipeline parameter.*

- **Tab 3 — Reliability Lab:** Houses the **Reliability Detector Audit**, evaluated with question-split cross-validation to prevent context leakage, with a **Train checker on clean runs** button and AUROC/calibration metrics.

![Results Page — Reliability Lab](docs/images/results-reliability-desktop.png)
*Results page (Reliability Lab tab): Question-split cross-validated reliability detector audit and training controls.*

---

### 6. Recommend (`/recommend`) — Hardware-Aware Setup Advisor
The **Recommend** page filters strictly measured, verified benchmark configurations to find the best setup for your target GPU or system RAM—without synthetic estimations.
- **Step 1 — Target Hardware & Usable VRAM:** Auto-detects your host machine (e.g., `NVIDIA GeForce RTX 4050 Laptop GPU (6GB VRAM)` → `4.9 GB` usable budget) and provides searchable presets across **NVIDIA Consumer**, **Apple Silicon**, **NVIDIA Cloud**, **CPU / System RAM**, and **Custom Limits**.
- **Latency & Priority Controls:** Lets you set a maximum latency target (in seconds) and choose an optimization priority (accuracy, speed, or balanced).
- **Recommended Setup & Alternatives:** Highlights the top verified configuration that fits your memory and latency envelope, followed by ranked next-best alternatives.

![Recommend Page](docs/images/recommend-desktop.png)
*Recommend page: Auto-detected host GPU profile, searchable hardware presets, usable VRAM budget, and verified setup recommendations.*

---

### 7. Try It (`/try-it`) — Interactive Document Q&A & Grounding Audit
The **Try It** page lets you test the RAG pipeline interactively on your own documents or sample passages and inspect how grounded each answer is.
- **Step 1 — Choose and prepare document:** Pick a built-in **SQuAD v2** sample passage, **Upload (PDF, TXT, MD)**, or **Paste text**, then click **Prepare document** to chunk and index it locally.
- **Step 2 — Ask a question:** Type any question (or pick suggested/test-topic prompts), adjust **Chunk size** and **Top-K**, and optionally toggle **Compare Mode** to run Configuration A and Configuration B side by side.
- **Step 3 — Read answer & inspect grounding:** Displays the generated answer, reliability confidence badge, per-stage latency breakdown (embedding, vector search, generation), and the exact retrieved chunks used as context.

![Try It Page](docs/images/try-it-desktop.png)
*Try It page: Document source selector (SQuAD v2 sample, file upload, or pasted text), question input with A/B compare mode, and grounding inspection.*

---

## 4. How We Tested

We evaluated our system on three public question-answering datasets stored locally in SQLite. **MS MARCO** (200 documents, 200 questions) contains real Bing search queries with short web passages, testing everyday factual lookup. **TriviaQA** (50 documents, 50 questions) pairs trivia questions with long Wikipedia extracts, testing whether chunking finds facts buried inside long articles. **SQuAD v2** (9 multi-paragraph documents, 50 validation questions) tests reading comprehension and includes unanswerable questions to check whether small models hallucinate.

To make metrics concrete, consider how **F1** and **Recall@K** work on a simple example. If the true answer is *"21,550 per year"* (3 words) and the model outputs *"bartenders make 21,550 per year"* (5 words), 3 words overlap: precision is 3/5 = 0.60, recall is 3/3 = 1.00, and F1 is their harmonic mean, **0.75**. Meanwhile, **Recall@3** simply checks whether *"21,550 per year"* appears anywhere inside the top 3 retrieved chunks (1 if yes, 0 if no).

All experiments ran locally on an NVIDIA GeForce RTX 4050 Laptop GPU (6 GB VRAM) with deterministic greedy decoding (temperature 0.0) and **30 questions per configuration** so we could compute 95 percent bootstrap confidence intervals. We changed one factor at a time around our baseline (chunk size 256, top-k 3, bge-small embedder, 0.5B Qwen generator, 4-bit quantization):

| Experiment | What Varied | What Stayed Fixed |
|:---|:---|:---|
| **1. Baseline** | Dataset (MS MARCO, TriviaQA, SQuAD v2) | Chunk 256, Top-K 3, bge-small, 0.5B model, 4-bit |
| **2. Chunk Size** | Chunk size (256 vs 512 words) | Top-K 3, bge-small, 0.5B model, 4-bit (all 3 datasets) |
| **3. Top-K** | Top-K (1, 3, 5 chunks) | Chunk 256, bge-small, 0.5B model, 4-bit (MS MARCO & SQuAD v2) |
| **4. Embedder** | bge-small vs all-MiniLM-L6-v2 | Chunk 256, Top-K 3, 0.5B model, 4-bit (MS MARCO & SQuAD v2) |
| **5. Quantization** | 4-bit vs 8-bit | Chunk 256, Top-K 3, bge-small, 0.5B model (SQuAD v2) |
| **6. Model Size** | 0.5B vs 1.5B parameters | Chunk 256, Top-K 3, bge-small, 4-bit (SQuAD v2) |
| **7. Reliability** | Confidence threshold (0 to 1) | Logistic Regression trained on all 523 evaluated answers |

---

## 5. The Experiments

### Experiment 1: Baseline Across Datasets
We wanted to know how much dataset difficulty alone changes RAG accuracy when the pipeline settings stay identical, expecting short web snippets to score higher than long encyclopedic articles. We ran our baseline setup (chunk size 256, top-k 3, bge-small embedder, 0.5B generator, 4-bit quantization) for 30 questions on each of the three datasets. MS MARCO performed best at **0.426 F1** and **0.967 Recall@3** (1.35 seconds median latency), SQuAD v2 scored **0.107 F1** with **0.467 Recall@3** (1.60 seconds), and TriviaQA scored **0.066 F1** with only **0.067 Recall@3** (2.69 seconds). MS MARCO excelled because its passages are brief and directly answer the query, whereas TriviaQA's long Wikipedia contexts caused retrieval to miss 28 out of 30 times, and SQuAD v2's unanswerable questions lowered average F1 even when passages were found. Our expectation was confirmed: retrieval recall sets an upper limit on answer quality.

![Experiment 1 Baseline](docs/figures/fig_09_exp1_baseline_bars.png)
*Figure 5: Baseline F1 (with 95% confidence intervals), Exact Match, and Recall@3 across datasets (30 questions each). Takeaway: MS MARCO achieves high retrieval recall (0.967), whereas TriviaQA misses most answers at 256-word chunks.*

### Experiment 2: Chunk Size (256 vs 512 Words)
We wanted to test whether doubling chunk size from 256 to 512 words would capture more context and rescue TriviaQA's low recall, expecting higher F1 at a modest speed cost. Keeping top-k at 3 and all model settings fixed, we tested 256 versus 512 words on 30 questions per dataset. On MS MARCO (0.426 vs 0.426 F1) and SQuAD v2 (0.107 vs 0.107 F1), F1 and Recall@3 did not change at all, while on TriviaQA F1 nudged up slightly from **0.066 to 0.070** while median latency jumped from **2.69 to 4.69 seconds**. Doubling chunk size failed to improve recall on TriviaQA because the relevant fact was still outranked by other paragraphs, yet the longer chunks forced the generator to process twice as many prompt tokens. Our expectation was wrong for these datasets, so we kept **256 words** as our default chunk size.

![Experiment 2 Chunk Size](docs/figures/fig_11_exp2_chunk_f1_recall.png)
*Figure 6: Effect of chunk size (256 vs 512 words) on F1 and latency across 30 questions per dataset. Takeaway: 512-word chunks add up to 2 seconds of latency without improving F1.*

### Experiment 3: Top-K (1 vs 3 vs 5 Chunks)
We wanted to find out how many retrieved chunks give the best balance between finding the answer and keeping prompts fast, expecting top-k 3 or 5 to beat top-k 1. We tested top-k values of 1, 3, and 5 at chunk size 256 on 30 questions each for MS MARCO and SQuAD v2. On MS MARCO, F1 followed an inverted U: **0.398** at top-k 1 (930 milliseconds), peaking at **0.426** at top-k 3 (1.35 seconds), and dipping to **0.409** at top-k 5 (2.22 seconds). On SQuAD v2, top-k 1 actually scored highest at **0.148 F1** in just **522 milliseconds** (26.8 tokens per second), whereas top-k 3 dropped to **0.107 F1** and top-k 5 took **2.73 seconds** for **0.114 F1**. Adding extra chunks beyond what is needed gives a small 0.5B model distracting context and roughly doubles generation time per step. We chose **top-k 3** as the balanced default for general search and **top-k 1** when speed matters most.

![Experiment 3 Top-K](docs/figures/fig_14_exp3_topk_f1_recall.png)
*Figure 7: F1 and median latency across Top-K values 1, 3, and 5 (30 questions per point). Takeaway: Top-K 3 maximizes MS MARCO accuracy, while Top-K 1 is more than twice as fast.*

### Experiment 4: Embedding Model (bge-small vs all-MiniLM-L6-v2)
We wanted to verify whether switching between two popular 384-dimensional local embedders changes downstream accuracy, expecting bge-small to match or beat MiniLM. After downloading the real MiniLM model weights so there was no fallback, we ran 30 questions on both MS MARCO and SQuAD v2 with identical chunking and generator settings. Both embedders achieved identical retrieval recall (**0.967** on MS MARCO, **0.467** on SQuAD v2), yet MiniLM produced higher downstream F1 on both datasets: **0.451 vs 0.426** on MS MARCO and **0.142 vs 0.107** on SQuAD v2, while adding about 0.5 seconds on SQuAD v2 (2.11 vs 1.60 seconds). Even at the same recall, MiniLM ranked the most helpful chunk slightly higher inside the top 3, giving the small generator cleaner context first. Our expectation was surprised: **all-MiniLM-L6-v2** proved to be the stronger embedder here.

![Experiment 4 Embedders](docs/figures/fig_17_exp4_embedders.png)
*Figure 8: Comparison of bge-small and real all-MiniLM-L6-v2 across 30 questions per dataset. Takeaway: MiniLM improves F1 on both datasets with identical Recall@3.*

### Experiment 5: Quantization (4-bit vs 8-bit)
We wanted to measure how much accuracy 4-bit compression costs on a small 0.5 billion parameter model compared to 8-bit precision, expecting 4-bit to be smaller and faster with a slight accuracy drop. We ran 30 SQuAD v2 questions with identical settings except switching between 4-bit (`Q4_K_M`) and 8-bit (`Q8_0`). On disk, 4-bit takes **468.6 MB** versus **644.4 MB** for 8-bit (27.3% smaller), and estimated runtime memory drops from **0.83 GB to 0.56 GB**. In the 30-question benchmark, 4-bit generated faster (**11.2 vs 10.0 tokens per second**, 1.60 vs 1.61 seconds median latency), while 8-bit raised F1 from **0.107 to 0.141** (+0.034 F1, though their 95% confidence intervals overlap). With only 0.5 billion parameters, rounding weights to 4 bits noticeably alters phrasing precision on reading comprehension. We recommend **4-bit** when memory is tight and **8-bit** for tiny models when 0.27 GB of extra memory is available.

![Experiment 5 Size and Memory](docs/figures/fig_19_exp5_quant_size_mem.png)
*Figure 9: GGUF disk size and estimated runtime memory for 4-bit, 8-bit, and unmeasured 16-bit precision. Takeaway: 4-bit quantization saves 27.3% disk space and 32.5% estimated memory.*

![Experiment 5 Quality and Speed](docs/figures/fig_21_exp5_quant_quality.png)
*Figure 10: Paired F1 (with 95% confidence intervals) and generation speed on SQuAD v2 (30 questions each). Takeaway: 8-bit gains +0.034 F1 within overlapping confidence intervals while 4-bit generates faster.*

### Experiment 6: Language Model Size (0.5B vs 1.5B)
We wanted to see whether tripling the language model from 0.5 billion to 1.5 billion parameters justifies the extra latency and memory on a 6 GB GPU, expecting higher F1 and slower speed. Running 30 SQuAD v2 questions with 4-bit quantization and bge-small retrieval, the 1.5B model boosted F1 by **73%**—from **0.107 to 0.185**—and raised Exact Match from **0.000 to 0.067**, while median latency increased by only **577 milliseconds** (from 1.60 to 2.18 seconds) and measured memory rose from **862 MB to 1,568 MB**. The larger model handled SQuAD v2's tricky unanswerable questions much better while still fitting comfortably on our GPU. Our expectation was confirmed: on a 6 GB laptop, **the 1.5B model** offers a strong accuracy upgrade at an acceptable speed cost.

![Experiment 6 Model Size](docs/figures/fig_23_exp6_modelsize_scatter.png)
*Figure 11: F1 (with 95% confidence intervals) vs median latency for 0.5B and 1.5B models on SQuAD v2 (30 questions each). Takeaway: The 1.5B model improves F1 by 73% while staying near 2.2 seconds.*

### Experiment 7: Reliability Checker
We wanted to test whether a lightweight classifier could catch wrong answers automatically without running a second expensive language model, expecting retrieval similarity and word overlap to separate right from wrong answers. We trained a Logistic Regression classifier across all **523 evaluated answers** (122 correct, 401 wrong) using four features: top vector similarity, similarity gap between first and second chunk, lexical overlap with the context, and an "I don't know" flag. The classifier achieved **0.776 AUROC** on the full 523-answer dataset (**0.611 AUROC** on held-out validation). When the generator hallucinated *"Les Misérables"* instead of *"Sunset Boulevard"* on a question, low lexical support and similarity flagged it as unreliable at 0.415 confidence. This confirms that cheap geometric and lexical signals catch many hallucinations, though stronger models or larger training sets are needed for higher precision.

![Experiment 7 ROC](docs/figures/fig_25_exp7_roc.png)
*Figure 12: ROC curve of the Logistic Regression reliability checker across 523 evaluated answers. Takeaway: Simple similarity and overlap features separate correct from wrong answers well above random chance (0.776 AUROC).*

---

## 6. All Configurations Compared

Below are the top configurations across all 14 controlled 30-question runs, ranked by F1 score:

| Rank | Dataset | Setup (Chunk, Top-K, Embedder, Model, Precision) | Questions | F1 | Recall@K | Median Latency | Measured Memory |
|:---:|:---|:---|:---:|:---:|:---:|:---:|:---:|
| **1** | MS MARCO | Chunk 256, Top-K 3, MiniLM, 0.5B, 4-bit | 30 | **0.451** | 0.967 | 1,356 ms | 906 MB |
| **2** | MS MARCO | Chunk 256, Top-K 3, bge-small, 0.5B, 4-bit | 30 | **0.426** | 0.967 | 1,347 ms | 293 MB |
| **3** | MS MARCO | Chunk 512, Top-K 3, bge-small, 0.5B, 4-bit | 30 | **0.426** | 0.967 | 1,330 ms | 860 MB |
| **4** | MS MARCO | Chunk 256, Top-K 5, bge-small, 0.5B, 4-bit | 30 | **0.409** | 0.967 | 2,219 ms | 835 MB |
| **5** | MS MARCO | Chunk 256, Top-K 1, bge-small, 0.5B, 4-bit | 30 | **0.398** | 0.967 | 930 ms | 832 MB |
| **6** | SQuAD v2 | Chunk 256, Top-K 3, bge-small, 1.5B, 4-bit | 30 | **0.185** | 0.467 | 2,175 ms | 1,568 MB |
| **7** | SQuAD v2 | Chunk 256, Top-K 1, bge-small, 0.5B, 4-bit | 30 | **0.148** | 0.433 | **522 ms** | 826 MB |
| **8** | SQuAD v2 | Chunk 256, Top-K 3, MiniLM, 0.5B, 4-bit | 30 | **0.142** | 0.467 | 2,105 ms | 924 MB |
| **9** | SQuAD v2 | Chunk 256, Top-K 3, bge-small, 0.5B, 8-bit | 30 | **0.141** | 0.467 | 1,606 ms | 926 MB |

In plain words, there is no single "best" setup for every situation. The **best accuracy** configuration uses MiniLM with chunk size 256 and top-k 3 (0.451 F1 on MS MARCO), and on harder reading comprehension the 1.5B model wins (0.185 F1 on SQuAD v2). The **fastest** setup is top-k 1 on SQuAD v2 at **522 milliseconds** (and 930 milliseconds on MS MARCO). The **best-balance** default is chunk size 256, top-k 3, MiniLM, and 0.5B 4-bit, hitting top MS MARCO accuracy in 1.36 seconds.

![All Configs Pareto](docs/figures/fig_30_all_pareto.png)
*Figure 13: F1 vs median latency across all 14 controlled 30-question configurations with the Pareto frontier marked. Takeaway: Setups on the dashed line offer the best accuracy for their speed.*

![Heatmap F1](docs/figures/fig_32_heatmap_f1.png)
*Figure 14: F1 heatmap across chunk size and Top-K for MS MARCO and SQuAD v2 (30 questions per cell). Takeaway: Chunk 256 with Top-K 3 wins on MS MARCO, while Top-K 1 leads for 0.5B on SQuAD v2.*

**Hardware Recommendations (Based on Measured Data):**

| Machine Tier | Recommended Setup | Measured Basis |
|:---|:---|:---|
| **4 GB GPU / Tight RAM** | 0.5B 4-bit + MiniLM, Chunk 256, Top-K 1 or 3 | Fits easily (~0.56 GB est. LLM + 0.27 GB embedder), 522–1,356 ms |
| **6 GB GPU (Tested RTX 4050)** | 1.5B 4-bit (for complex QA) or 0.5B 8-bit, Chunk 256, Top-K 3 | 1.5B measured at 1,568 MB (0.185 F1 on SQuAD v2, 2.18 s) |
| **8 GB+ GPU** | 1.5B 4-bit or 8-bit, Chunk 256, Top-K 3, MiniLM | Plenty of VRAM headroom for larger context windows |

---

## 7. Quantization Explained

Think of quantization like writing a cooking recipe. If you write every ingredient to four decimal places—1.2537 cups of flour—that is **16-bit precision**: exact, but bulky to store and slow to read. **8-bit quantization** rounds to one decimal place (1.3 cups), and **4-bit quantization** rounds to the nearest quarter-cup (1.25 cups). The dish still turns out nearly the same, the recipe book is much thinner, and you can read it faster.

In our pipeline, quantization sits inside the local model loader, where weights are stored in compact GGUF files and offloaded to GPU layers. Below are our real measurements for the 0.5 billion parameter Qwen model on 30 SQuAD v2 questions:

| Metric | 4-bit (`Q4_K_M`) | 8-bit (`Q8_0`) | 16-bit (`fp16`) | Difference (4-bit vs 8-bit) |
|:---|:---|:---|:---|:---|
| **File Size on Disk** | 468.6 MB | 644.4 MB | Not measured | **27.3% smaller** |
| **Estimated Runtime Memory** | 0.56 GB | 0.83 GB | 1.45 GB (est.) | **32.5% lower** |
| **Median Latency (30 Qs)** | 1,598.3 ms | 1,605.8 ms | Not measured | Virtually tied (-7.5 ms) |
| **Generation Speed (30 Qs)** | 11.2 tok/s | 10.0 tok/s | Not measured | **12.0% faster** |
| **SQuAD v2 F1 (30 Qs)** | 0.107 | 0.141 | Not measured | **-0.034 F1** (8-bit higher) |

**Honest statistical note:** At 30 questions per setting, the 95 percent bootstrap confidence intervals for 4-bit (`0.044–0.176`) and 8-bit (`0.071–0.224`) overlap. So while 8-bit scored higher on average (+0.034 F1), the accuracy difference is within sampling noise at n=30 and would need 100+ questions to confirm with high confidence.

---

## 8. Problems We Faced and How We Solved Them

- **Stuck "running" runs forever:** Active benchmark jobs lived only in server memory, so any crash or restart left SQLite rows permanently marked "running" (6 stuck runs in our early database). We added an automatic startup cleanup routine that marks orphaned jobs as failed and updated the cancel endpoint to update the database directly. This taught us never to rely solely on in-memory task state for persistent job status.
- **Crash from simultaneous model calls:** Running a benchmark while also answering a user query caused two async threads to call the same C++ `llama.cpp` instance at once, triggering a fatal tensor assertion crash. We added an event-loop-scoped lock around every local model and embedder call so C++ inference runs safely one call at a time. We learned that C++ inference bindings are rarely thread-safe without explicit serialization.
- **UI freezing during indexing:** Calling synchronous model inference and embedding directly on FastAPI's main event loop blocked all HTTP requests, causing checkboxes and tabs to hang. We offloaded inference to background worker threads and batched embeddings in groups of 16 with tiny async yields between batches. That kept web response times snappy even under heavy GPU load.
- **502 Bad Gateway on model tests:** Clicking "Test" on an un-downloaded model triggered a multi-gigabyte download inside an interactive web request, hitting Vite's 30-second proxy timeout. We added a local disk check first so un-downloaded models return an immediate message, added proper embedding test support, and increased proxy timeouts. Interactive endpoints should never trigger long blocking downloads.
- **IPv6 connection refused in Edge:** Windows Microsoft Edge resolved `localhost` to IPv6 `::1` while Vite only listened on IPv4 `0.0.0.0`, showing `ERR_CONNECTION_REFUSED`. Configuring Vite for dual-stack `::` binding and pointing the backend proxy directly to IPv4 `127.0.0.1` fixed the issue across Edge, Chrome, and Playwright.
- **Contaminated memory readings:** Early runs recorded idle Windows memory (`< 250 MB`) instead of active model memory, which could mislead hardware recommendations. We wrote an audit script that flags runs below 250 MB as invalid/contaminated so they are excluded by default.
- **Duplicate dataset ingestion errors:** Re-ingesting a Hugging Face dataset caused SQLite primary-key collisions, and SQuAD v2 preview rows repeated identical answers (`France,France,France`). We added atomic cleanup before re-ingestion, content-hashed document IDs, and answer deduplication.
- **MiniLM silent fallback:** We discovered that even if MiniLM was selected, our local loader checked for `bge-small` on disk first and silently reused `bge-small` weights! We downloaded the real MiniLM GGUF weights and fixed the loader to resolve each model's own file before falling back, making Experiment 4 a genuine comparison.

---

## 9. Conclusion

**Five Key Findings:**
1. **Retrieval sets the ceiling:** MS MARCO achieved **0.451 F1** (`0.967` Recall@3, 30 questions), whereas TriviaQA scored **0.066 F1** (`0.067` Recall@3, 30 questions) because long Wikipedia contexts hid the answer span.
2. **Generation dominates latency:** Across **523 evaluated answers**, LLM generation accounted for **94.1%** (`2,034.6 ms`) of total request time while vector search took **0.09 ms**.
3. **Top-K=1 is a speed lever, Top-K=3 is the accuracy sweet spot:** Top-K 1 ran in **522 ms** on SQuAD v2 (30 questions), while Top-K 3 peaked at **0.426–0.451 F1** on MS MARCO (30 questions).
4. **Model size matters more than quantization on hard QA:** Moving from 0.5B to 1.5B boosted SQuAD v2 F1 by **73%** (**0.107 to 0.185 F1**, 30 questions), whereas 4-bit vs 8-bit differed by **0.034 F1** (within 95% CIs) while saving **27.3%** disk space.
5. **Cheap signals catch hallucinations:** Training Logistic Regression on **523 answers** achieved **0.776 AUROC** using only vector similarity, gap, lexical support, and an "I don't know" flag.

**Honest Limitations:**
- Although all 14 final experiments used **30 questions per configuration**, larger **100+ question** sweeps are needed to shrink confidence intervals on subtle differences like 4-bit vs 8-bit quantization.
- We tested two small models (`0.5B` and `1.5B`) on one laptop GPU (`RTX 4050 6 GB`) and three English datasets.
- Search currently uses dense vectors only; adding keyword matching (BM25) would likely help entity-heavy datasets like TriviaQA.

**Future Work:**
1. Add hybrid dense + BM25 keyword retrieval to improve TriviaQA recall.
2. Run 100-question sweeps to unlock narrower bootstrap confidence intervals.
3. Benchmark `3B` quantized models on 8–12 GB GPUs and compare against unquantized `fp16` baselines.

---

# Part 2: Technical Appendix

### Project Structure
```text
pramaan-ai/
├── README.md                         # Complete project explanation and Technical Appendix
├── SCRIPT.md                         # 4-person word-for-word faculty presentation script
├── .gitignore                        # Ignores caches, .env, build artifacts, and backup_* folders
├── backend/
│   ├── app/                          # FastAPI app, jobs.py, pipeline/, runners/, reliability/, routes/
│   ├── tests/                        # Pytest suite (endpoints, pipeline, local-only, run lifecycle)
│   ├── pyproject.toml                # Python dependencies, Ruff, Mypy, and Pytest config
│   ├── .env.example                  # Sample environment variables
│   └── pramaan.db                    # SQLite database (runs, configs, datasets, answers, metrics)
├── frontend/
│   ├── src/                          # React 19 + TypeScript pages (Home, Guide, Models, Benchmark, Results, Recommend, TryIt)
│   ├── e2e/                          # Playwright E2E + Axe accessibility tests
│   └── package.json                  # Frontend dependencies & scripts
├── data/models/                      # Local GGUF weights (Qwen2.5-0.5B, Qwen2.5-1.5B, bge-small, MiniLM)
├── docs/
│   ├── figures/                      # Reproducible 200-DPI Matplotlib PNG charts
│   └── images/                       # Desktop & mobile screenshots
├── results/export/                   # Exported CSV tables (benchmark_results.csv, pareto_configs.csv)
└── scripts/                          # verify.ps1, verify.sh, make_report_figures.py, make_report.py, audit_runs.py
```

### Parameters Reference

| Parameter | Value(s) Used | Meaning | Effect of Changing |
|:---|:---|:---|:---|
| `chunk_size` | `256`, `512` words | Words per document chunk | Larger captures wider context but slows LLM prefill |
| `overlap` | `32` words | Repeated words across chunk boundaries | Higher prevents cut sentences but adds chunks |
| `top_k` | `1`, `3`, `5` | Chunks passed to generator | Higher raises recall up to a point, then adds noise & latency |
| `temperature` | `0.0` | Sampling randomness | `0.0` = greedy deterministic decoding for repeatable runs |
| `max_tokens` | `64` (`32` for `/models/test`) | Max generated tokens | Higher allows longer answers at linear latency cost |
| `n_ctx` / `n_gpu_layers` | `2048` (LLM), `512` (emb); `32` GPU layers | Context window & CUDA offload | Offloading 32 layers keeps 0.5B/1.5B weights on GPU |
| `quantization` | `Q4_K_M`, `Q8_0` | GGUF weight bit-width | `Q4_K_M` saves ~27% disk; `Q8_0` preserves slightly more precision |
| `embedding_batch_size` | `16` | Texts per worker-thread call | Smaller batches keep FastAPI responsive during indexing |

### Install and Run
```powershell
# 1. Backend setup & start
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -e ".[ml,dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --host 0.0.0.0

# 2. Frontend setup & start (new terminal)
cd frontend
npm install
npm run dev
# Open http://localhost:5173
```
Create `backend/.env` with `LOCAL_RUNNER=true`, `DATABASE_URL=sqlite:///./pramaan.db`, `OFFLINE_MODE=false`.

### Reset Past Run Data (Keep Datasets & Models)
```powershell
backend\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('backend/pramaan.db'); [c.execute(f'DELETE FROM [{t}]') for t in ['answers','config_metrics','run_configs','jobs','runs','showcase_items','detector_models','model_cache','indexes']]; c.commit(); c.execute('VACUUM'); c.close()"
```

### Run Tests & Regenerate Figures
```powershell
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1
backend\.venv\Scripts\python.exe scripts/make_report_figures.py
```

### Troubleshooting
- **Edge shows `ERR_CONNECTION_REFUSED`:** Start Vite via `npm --prefix frontend run dev` (uses dual-stack `host: '::'` in `frontend/vite.config.ts`).
- **Model test says "not downloaded yet":** Click **Download** in `/models` Local Model Manager first.
- **Stuck `"running"` run after crash:** Restart the backend; `cleanup_orphaned_runs()` marks orphaned jobs as `"failed"` automatically.

### Database Run IDs Behind Every Table (Traceability)
- **Exp 1 Baselines (`n=30`):** `run_59b7581f` (MS MARCO), `run_1e47301b` (TriviaQA), `run_05424c3d` (SQuAD v2)
- **Exp 2 Chunk 512 (`n=30`):** `run_80850b20` (MS MARCO), `run_9f13fc04` (TriviaQA), `run_ee55eb71` (SQuAD v2)
- **Exp 3 Top-K (`n=30`):** `run_17b21fa1` (`k=1` MS MARCO), `run_1f4f6c3b` (`k=5` MS MARCO), `run_ddac295d` (`k=1` SQuAD v2), `run_b4d6b74b` (`k=5` SQuAD v2)
- **Exp 4 MiniLM (`n=30`):** `run_35e92b14` (MS MARCO), `run_ac0ca7bc` (SQuAD v2)
- **Exp 5 Quantization (`n=30`):** `run_05424c3d` (`Q4_K_M`), `run_96e06fa3` (`Q8_0`)
- **Exp 6 Model Size (`n=30`):** `run_05424c3d` (`0.5B`), `run_25b6ec64` (`1.5B`)
- **Running Example:** `run_5767acf2` (`q_microsoft_ms_marco_1_ef5076905f`)

### Credits & Licenses
- **Pramaan AI:** MIT License (`backend/pyproject.toml`).
- **Models:** `Qwen/Qwen2.5-0.5B-Instruct` & `Qwen2.5-1.5B-Instruct` (Apache-2.0), `BAAI/bge-small-en-v1.5` (MIT), `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0).
- **Datasets:** `microsoft/ms_marco`, `mandarjoshi/trivia_qa`, `rajpurkar/squad_v2` via Hugging Face Datasets Server.
