# Cat-1 high-score input-quality analysis

Threshold: same_bug_score >= 0.8. Classification is purely textual and deterministic (no LLM).

## Headline numbers

1. Total Cat-1 pairs: **1000**
2. same_bug_score >= 0.8: **88**
3. Degenerate high-score pairs: **37 (42.05%)**
4. Non-degenerate high-score pairs: **51 (57.95%)**
5. Score stats:

   - degenerate same_bug_score: min 0.82 | median 0.92 | mean 0.9124 | max 0.99 | sd 0.0519
   - degenerate embedding_score: min 0.4457 | median 0.6511 | mean 0.6851 | max 1.0 | sd 0.1612
   - non-degenerate same_bug_score: min 0.81 | median 0.88 | mean 0.8896 | max 0.98 | sd 0.0523
   - non-degenerate embedding_score: min 0.3946 | median 0.6569 | mean 0.6585 | max 0.8978 | sd 0.0872

6. Raw >= 0.8 rate before filtering: **8.8%** (88/1000)
7. Rate after excluding degenerate inputs: **6.07%** (51/840); 160 of all 1000 Cat-1 pairs have a degenerate side
8. Judge insufficient_information among high-score pairs: **true 7**, **false 81**

Crosstab: insuf_true_degenerate=7, insuf_true_non_degenerate=0, insuf_false_degenerate=30, insuf_false_non_degenerate=51

Rule fires (per side, high-score pairs): R1_empty_body=2, R2_title_only=44, R3_le5_meaningful_words=53, R4_lt25_useful_chars=32, R5_unfilled_template=33

Thin-but-passing high-score pairs (a side with <= 10 meaningful words that no rule caught): 11

## 10 highest-scoring non-degenerate pairs

| same_bug | emb | rank | insuf_info | query | query title | candidate | candidate title |
|---|---|---|---|---|---|---|---|
| 0.98 | 0.798 | 1 | False | 327554 | Completely broken translation in code-server | 323289 | Code Server Display Language Broken |
| 0.98 | 0.791 | 1 | False | 328330 | Local harness doesn't have all tools available when sending first message in new chat in Agents Window | 321882 | Chats created from the Agents window against Local sessions don't get tools in their first message |
| 0.98 | 0.720 | 1 | False | 327582 | Chats system model - tracker issue | 322934 | Communicate session and chat model through clear UI structure |
| 0.97 | 0.688 | 2 | False | 327216 | Slash commands (e.g. /chronicle, plugin skills) not listed in AHP until first message — regression | 324645 | Agent Host: runtime slash commands (e.g. /chronicle) don't autocomplete in the new-session composer |
| 0.96 | 0.852 | 2 | False | 327135 | Language model unavailable | 323690 | Language model unavailable |
| 0.96 | 0.685 | 3 | False | 327216 | Slash commands (e.g. /chronicle, plugin skills) not listed in AHP until first message — regression | 321934 | AH code completion does not show plugin slash commands until first request |
| 0.96 | 0.565 | 3 | False | 328277 | Changing the reasoning effort causes overwrite of provider entry in chatLanguageModels.json | 325069 | Custom chat model settings collide when multiple providers expose the same model id |
| 0.95 | 0.898 | 1 | False | 327135 | Language model unavailable | 322132 | Language model unavailable |
| 0.95 | 0.636 | 2 | False | 327622 | Chat function | 323182 | Getting error in co-pilot chat - 'Language Model Unavailable' |
| 0.94 | 0.695 | 1 | False | 327364 | [Bug] `chat.sessionSync.enabled` cannot be enabled in `1.131.0-insider`, due to purported organisation-instituted restrictions, despite no organisational accounts added. | 320335 | Can't turn on Chat Session Sync (`chat.sessionSync.enabled`) |

## Rules

- `R1_empty_body` - body is empty/whitespace only
- `R2_title_only` - after stripping template scaffolding the body is empty, or adds <= 2 meaningful words beyond the title
- `R3_le5_meaningful_words` - <= 5 meaningful words of reporter text
- `R4_lt25_useful_chars` - < 25 useful characters of reporter text
- `R5_unfilled_template` - recognised issue template whose filled-in text is <= 3 meaningful words or < 15 useful chars

A pair is degenerate when any rule fires on either side. Meaningful words exclude stopwords, tokens shorter than 3 chars, and template-supplied lines (env labels, section headings, stock one-word answers).
