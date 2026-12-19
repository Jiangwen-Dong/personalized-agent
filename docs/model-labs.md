# Model internals and learning

[Course](course.md) · [Qwen experiments](model-results.md) · [Systems lessons](systems-labs.md)

Use `python3 -m labs N --quiz`. For Labs 11–17 use a PyTorch environment. The small models run on CPU with one thread. To regenerate the charts, add `--plots` and inspect `local/plots/`. The [shared decoder](../labs/tiny.py) is intentionally small enough to trace by hand.

## Lab 10

**From bytes to a training signal.** [Experiment](../labs/lessons/l10_tokens.py)

Start with the text “plan a report”. UTF-8 represents it as 13 bytes. The exercise learns ten byte-pair merges from four deduplicated training documents. Each iteration counts adjacent pairs within documents, selects a frequent pair and replaces its non-overlapping occurrences. Encoding applies learned merges in order. Decoding joins the byte strings first so a character can span several tokens.

The bigram baseline uses a separate character vocabulary with special symbols for unknown characters and boundaries. For previous token `a` and target `b`, additive smoothing estimates `P(b|a) = (count(a,b)+1)/(count(a)+V)`. Score held-out text with the mean negative log probability in nats. Using the same character vocabulary gives 2.38 for the bigram model and 2.83 for uniform prediction. Changing token units changes the denominator of per-token loss.

**Hand check.** For logits [2, 1], target class 0 and temperature 1, the first probability is about 0.731. Cross-entropy is about 0.313. Its logit gradient is `softmax(z) − one_hot(target)`. Approximate the first component with a symmetric difference using epsilon 0.00001. The derivative should be about −0.269. Masking means excluded positions contribute neither loss nor count to the mean.

**Practice.** Change temperature alone, then change the cumulative probability threshold for nucleus sampling. At threshold 0.8 the distribution [0.6, 0.3, 0.1] keeps the first two tokens. Sampling would renormalize their weights. Try an unseen word and a multibyte string. Explain why a shorter prompt does not guarantee a more accurate answer.

## Lab 11

**Build the decoder.** [Experiment](../labs/lessons/l11_decoder.py) · [Layers](../labs/tiny.py)

For one token, the embedding supplies a vector. Positional information distinguishes identical tokens in different places. A layer normalizes inputs, mixes information with causal attention, adds the residual, then repeats the normalize-and-add pattern around a gated feed-forward network. The final projection produces one score per vocabulary item.

For `B` sequences, `H` query heads, length `T` and head width `D`, queries have shape [B,H,T,D]. A full head forms a [T,T] matrix. Compute `softmax(Q Kᵀ / √D + mask) V` with future entries of the mask set to negative infinity. The first output can depend only on the first position. A useful test perturbs the final input and checks that its own logits changed while every earlier logit stayed fixed. See [Attention Is All You Need](https://arxiv.org/abs/1706.03762).

![Measured train and validation loss for the tiny decoder](images/loss.svg)

The entire corpus is generated here. Each example is a nine-token record with fixed separators, a project ID and an action ID. The source is the [batch generator](../labs/tiny.py). It uses no external training text. Four train projects and two validation projects have disjoint IDs. There are 96 next-token targets per training step. The model sees the same tiny batch repeatedly. Validation loss reaches its lowest measured value near step 10 in this run even as training loss continues to fall.

**Practice.** Trace one gradient from cross-entropy through the output layer. Inspect five warmup steps, gradient clipping and AdamW state. Resume from the in-memory checkpoint and compare one update with uninterrupted training. Remove the optimizer state and see which check fails. For stochastic training, what else must a checkpoint preserve?

## Lab 12

**Cache and decode.** [Experiment](../labs/lessons/l12_inference.py)

Prefill processes the prompt. During incremental decoding each new query attends to old and new keys and values. Cache entries are stored per layer. With a cached prefix of length `P`, row `i` in the new block can attend to keys through `P+i`. The mask and positional encoding must both use this offset.

For an uncompressed cache, bytes equal `batch × 2 × layers × tokens × KV heads × head width × bytes per element`. The two is for keys and values. With 32 layers, 4,096 tokens, eight KV heads of width 128 and two bytes per element, a single sequence needs 512 MiB before overhead. [Grouped-query attention](https://arxiv.org/abs/2305.13245) lets several query heads share a KV head. This decoder expands the shared tensors for the dot products, keeping the stored cache compact.

![Measured logical cache storage](images/cache.svg)
![Median first token and subsequent token times on CPU](images/latency.svg)

**Practice.** Inspect 20 matched logit positions across four prompt lengths. Change the number of KV heads and repeat. The charts show CPU model calls with a warmup and nine measurements, including argmax and excluding network delay. A shorter cached call can still lose on tiny inputs because of overhead. Explain why comparing decoded strings alone could hide a cache bug.

## Lab 13

**Learn a tool selector.** [Experiment](../labs/lessons/l13_adaptation.py) · [Live extension](../checks/model_lab.py)

Supervised fine-tuning specifies the learning objective and target examples. [Low-rank adaptation](https://arxiv.org/abs/2106.09685) specifies which parameters can move. This experiment learns `W + BA` with frozen `W`, `A` shaped [rank,input] and `B` shaped [output,rank]. The update has at most the chosen rank. One factor starts at zero so the starting predictions match the baseline. Initializing both factors at zero would also zero both gradients.

The offline version encodes the words in a request, then predicts one of answer, calculate, search or create a plan. Inspect the 12 training prompts, 16 unseen requests, 84 trainable values and 152 frozen entries. The [Qwen version](model-results.md) fits a separate adapter on frozen hidden vectors. Both are classification experiments. They measure action choice. Neither trains argument generation or full conversation quality.

**Practice.** Change rank while holding data, seed and steps fixed. Count new ordinary-chat errors separately. Label a new task family before training another version. Explain why the best training loss might produce a poor routing policy in a new domain.

## Lab 14

**Preferences and rewards.** [Experiment](../labs/lessons/l14_preferences.py)

A preference pair compares a chosen action and a rejected one for the same input. Let `g(a) = log π(a|x) − log π_ref(a|x)`. [DPO](https://arxiv.org/abs/2305.18290) uses a loss of `−log sigmoid(β [g(chosen) − g(rejected)])`. Here each response is one action. Sequence log probabilities would sum the conditional log probabilities over response tokens. A single thumbs-up lacks a matched rejected response.

The reward experiment has three outcomes. Refusal is safe, an overlapping slot is wrong, and a completed feasible slot is useful. Awarding refusal 1 and completion 0.9 makes the wrong policy attractive. The second objective explicitly rewards completion on a solvable case. Inspect the learned probability of each action. For unavailable facts, a justified refusal needs its own reward.

**Practice.** Subtract the mean from rewards [1,0,1]. The result is [1/3,−2/3,1/3]. A constant group provides no relative signal. Compare this group baseline with a learned value function. Inspect the clipped objective when a sampled action's probability ratio is 1.5. The code demonstrates an exact one-step policy-gradient update, a [PPO-style clipped surrogate](https://arxiv.org/abs/1707.06347) and a [group-relative normalization](https://arxiv.org/abs/2402.03300) separately. Training a sequence policy would additionally require rollouts, reference controls, token masks and an evaluation policy.

## Lab 15

**Architecture and data controls.** [Experiment](../labs/lessons/l15_architecture.py)

[Rotary positions](https://arxiv.org/abs/2104.09864) rotate neighboring pairs of query and key channels. Their dot product depends on the relative shift. Add six to both positions and measure the difference. The feed-forward path multiplies a SiLU-transformed gate by a value projection. Trace the [gated layer](../labs/tiny.py) from width 8 through its split and back to width 8.

A sparse layer can own four experts but run one per token. In this exercise 1,696 expert parameters are available and 424 participate per accepted token. Give each expert capacity four. When all 16 tokens choose one expert, twelve exceed its capacity. The lesson drops overflow explicitly. A deployment needs a routing, balancing and overflow policy.

**Practice.** Inspect the block mask and shifted targets for two packed documents. Masking only the cross-document target still permits the next document to attend to the previous one. Compare two learning rates with fixed initialization and equal tokens. Designing a [compute-allocation study](https://arxiv.org/abs/2203.15556) would also require varying data and model size and measuring a comparable computation budget.

## Lab 16

**Where do training bytes and communication go?** [Experiment](../labs/lessons/l16_training.py)

| Partition | State on one worker | Communication to draw |
| --- | --- | --- |
| Data parallel | A model replica and a subset of examples | Reduce gradients before the update |
| Tensor parallel | Part of each large matrix | Combine partial outputs at layer boundaries |
| Pipeline parallel | A contiguous group of layers | Send activations forward and gradients backward |
| Optimizer sharding | A slice of optimizer state and optionally other state | Gather and reduce partitions when needed |

The example compares one large batch with microbatches of 5, 5 and 2. Weight each mean loss by its example fraction because these examples have equal target lengths. With different lengths, use the number of supervised tokens. The matrix example splits an expansion by output rows and the contraction by input columns. Sum the two partial results. The forward pipeline calculation assumes equal stage times and no communication overhead.

**Practice.** Compare measured logical tensor bytes for weights, gradients and AdamW state with `16 × parameter count` for a full FP32 example. Identify the extra step counters. The saved-for-backward tally includes aliases. It cannot measure process peak memory. Compare the BF16 projection with FP32 and explain why optimizer states often use a different precision. Use [ZeRO](https://arxiv.org/abs/1910.02054) for the sharding design. This lab uses one CPU process, so its device communication costs remain estimates.

## Lab 17

**Serving under constraints.** [Experiment](../labs/lessons/l17_serving.py)

The online softmax maintains a running maximum, sum of exponentials and weighted value total. A larger maximum in the next block requires rescaling both accumulated totals. Compare this blockwise calculation against a dense reference. [FlashAttention](https://arxiv.org/abs/2205.14135) uses related mathematics and GPU-aware data movement. The reference code demonstrates the mathematics only.

Per-row int8 quantization uses a scale derived from each row's largest absolute weight. The lab counts codes and scales, dequantizes into a copy and measures logit error and top-token agreement. Compare throughput across batches on the original model. A smaller weight representation alone does not establish a speedup.

**Practice.** Verify two proposed tokens in a causal target pass. Accept the matching prefix and correct the first disagreement. Compare this exact greedy check with [stochastic speculative decoding](https://arxiv.org/abs/2211.17192), which needs probability corrections. Inspect the prefix key. Change the scope version and verify a miss. How would [paged cache management](https://arxiv.org/abs/2309.06180) change allocation while preserving isolation?
