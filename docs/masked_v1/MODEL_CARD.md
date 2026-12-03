# Local model configurations

The controlled follow-up uses Llama 3.2 3B Instruct, a different checkpoint from the earlier Llama 3.1 8B headline contrast. The smaller checkpoint allows the F16 reference and both derived variants to run on the same 16 GB Apple M5. Conclusions concern this specific checkpoint and quantization recipes. All three use the same tokenizer and model-supplied chat template. The runner checks the runtime template digest before each block.

The public Ollama source tag was llama3.2:3b-instruct-fp16. The registry manifest, its hash, model blob hash, quantizer and runtime identity are embedded in the run specification. Both Q4_0 and Q8_0 were built directly from that byte-identical GGUF. Provenance starts at the distributed F16 file. No independent conversion from Meta's safetensors release was performed. The source and derived weights remain subject to the applicable Llama licence. The study package contains hashes and build instructions.

| Variant | Weight SHA-256 |
|---|---|
| F16 reference | e2f46f5b501c2982b2c495a4694cb4e620aabfa2c37ebb23a90ffc8cce93854b |
| Q4_0 | 1167ee14e2d9c65ea3df215a36f1333755d34c7e6dea81c0a9beb11b2bee0482 |
| Q8_0 | 77f064c1f5a871c958474e19dd9bc82487e170ba1c8fb926f2c07512d1df5bbe |

The local runner uses one slot, 4096 context tokens, a 512-token completion cap, temperature zero, seed zero, F16 key/value cache and GPU offload. It starts a fresh server for each model block and orders cells by a deterministic hash within the block. Each model receives identical messages for a given question and condition. This design controls within-model condition order. A fixed model-block order can still confound timing comparisons, which are outside the primary claim. [Run specification and complete registry record](../../results/masked_v1/pilot/run_spec.json)
