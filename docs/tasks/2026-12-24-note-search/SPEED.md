---
task: 2026-12-24-note-search
stage: design
summary: "How the speed test S0 ran on 2026-12-24, with the exact versions and checksums that the build uses."
---

# Speed test S0

Results are in `DESIGN-PLAN.md`. The code, packages and models were in a temporary folder and are deleted.

## How it was measured
- Made-up notes from word lists, about 10 topics. 10,000 sections in 1,516 notes gave 12,747 parts; 30,000 in 4,501 notes gave 38,131.
- Words per section: middle 93, average 175, longest 3,399. 11% have over 300 words and were cut as in C4.
- The vectors are real, from the model of C2.
- Each search was a new process that did all parts of the budget and printed 5 sections. 20 different questions ran one after the other. The time is from before the start of the process to its end.
- "Newly copied files": the packages, models and index were copied to a new folder, then searched once. Done 2 times.
- Network: `lsof` listed the sockets of 3 searches, each held open for 8 more seconds. A control program with a connection was seen. Then macOS blocked all network for 1 search, and it still gave 5 results.
- `ORT_DISABLE_TELEMETRY=1` was set. The files of ONNX Runtime 1.28.0 do not contain that setting's name or an `events.data.microsoft.com` address.

## Versions
Python 3.12.12. onnxruntime 1.28.0, tokenizers 0.23.3, numpy 2.5.5, which pull in huggingface_hub 2.8.0 and hf-xet 1.8.2. Without pip: about 150 MB.

## Models
Files from huggingface.co at a fixed version. SHA-256 of each file:

`Snowflake/snowflake-arctic-embed-s` at `e596f507467533e48a2e17c007f0e1dacc837b33`:
- `onnx/model_int8.onnx`: `f93ff225320628d2e88baf2a395cae791b0e3b27edf5c70bf7b312a4d3260c14`
- `tokenizer.json`: `91f1def9b9391fdabe028cd3f3fcc4efd34e5d1f08c3bf2de513ebb5911a1854`

`cross-encoder/ettin-reranker-17m-v1` at `9e4aa35321a6dd1a43ca313f500c4b4f7cfb5cc6`:
- `onnx/model_qint8_arm64.onnx`: `b485f6bf9da93544a6caee44c3170d12db4d5aa35350ea21d1dfd4a8281ed903`
- `tokenizer.json`: `28c5e078e4c52aa37cf0e6de1a212878f3dbd58dd1c70466298efe0b6b86db35`
- `2_Dense/model.safetensors`: `85e9596d9250a871deb159fb5db6979e910b4cf181d05c806733c49bc43d47c8`
- `3_LayerNorm/model.safetensors`: `de99fa351fb4badb74b56e85fa70b5bbd3fcf4d0e74de79eb749dba1e9e28b4a`
- `4_Dense/model.safetensors`: `654827171b89c76d19d663162243f38d63d1ba812ac1ec9c1b36512f1a8e9ce8`

## For the build
- Meaning: the vector is the first token's row, scaled to length 1. Only the question gets the text `Represent this sentence for searching relevant passages: ` in front.
- Second look: the first token's row goes through `2_Dense`, GELU, `3_LayerNorm`, then `4_Dense`. Cut only the section, never the question.
- The page's scores are 6.59, 10.50, 8.56, 10.00. Ours are 6.67, 10.42, 8.49, 10.04.
- `model_qint8_arm64.onnx` is for Apple silicon and other ARM processors. An Intel or AMD computer needs another file from the same page.
