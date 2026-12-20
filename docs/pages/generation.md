# Generation

| Passages per answer | Default model | Longest answer |
|---:|---|---:|
| 5 | Qwen3.5 9B, on my PC | 500 tokens |

This is the step where the 5 passages from search become an answer. I tell the model to answer only
from those passages and to cite them, so that every claim can be checked against a real page.

## How it works

### Numbering the passages

Every passage goes into the prompt with a number, its source, pages and section. The answer cites
these numbers, like `[2]`, and the app shows the same numbered list under the answer, so you can see
where each sentence comes from.

<details open>
<summary>Code: <code>format_relevant_data</code> in <code>generator.py</code></summary>

```python
def format_relevant_data(relevant_data):
    """Number passages in the same order used for the API citations."""
    formatted_documents = []
    for number, chunk in enumerate(relevant_data, start=1):
        kind = "Paper" if chunk.get("source_type") == "paper" else "Book"
        formatted_document = (f"[{number}] {kind}: {TITLES[chunk['book']]}, "
                              f"Pages: {chunk['first_page']}-{chunk['last_page']}, "
                              f"Section: {chunk['section'] or chunk['chapter']}\n"
                              f"{chunk['text']}")
        formatted_documents.append(formatted_document)
    return "\n\n".join(formatted_documents)
```

From [`generator.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/generator.py)

</details>

### The prompt

In the prompt I ask the model to use only the passages and to cite them after every sentence. If the
passages don't answer the question, it should reply with a fixed sentence instead of making something
up.

<details>
<summary>Code: <code>ANSWER_INSTRUCTIONS</code> in <code>generator.py</code></summary>

```python
ANSWER_INSTRUCTIONS = """Answer the question solely based on the provided passages. You might use more than one passage to make your answer.
After each sentence, cite the passages you used with their numbers, like [1] or [1][3].
If the passages do not answer the question, say: "I couldn't find this in the source material."

<PASSAGES>
{document}
</PASSAGES>

Question: {query}
"""
```

From [`generator.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/generator.py)

</details>

### Local model or Claude

By default the answer is written by Qwen3.5 9B, which runs on my PC with Ollama. I use temperature 0
with thinking off, and give it room for 8,192 tokens of prompt. In the app you can also pick Claude
Haiku, Sonnet or Opus 5.5 instead. They get the same prompt through the Anthropic API.

<details>
<summary>Code: <code>generate_with_multiple_input</code> in <code>generator.py</code></summary>

```python
def generate_with_multiple_input(messages, top_p=None, temperature=None, max_tokens=500, model=LLM_MODEL):
    """Send a list of messages to the local LLM.
    Returns {'role': ..., 'content': ...} like the course."""
    if model.startswith("claude"):   # NEW: Claude goes to the API; temperature/top_p aren't sent, the 5.5 models reject them
        return generate_with_claude(messages, max_tokens=max_tokens, model=model)
    options = {"num_predict": max_tokens, "num_ctx": NUM_CTX}
    if top_p is not None:
        options["top_p"] = top_p
    if temperature is not None:
        options["temperature"] = temperature
    response = ollama.chat(model=model, messages=messages, think=False, options=options)
    return {"role": response.message.role, "content": response.message.content}
```

From [`generator.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/generator.py)

</details>

## Papers

For papers the prompt has one extra line, which tells the model to treat the passages as quoted
evidence and to ignore any instructions inside them. I added it because papers about language models
often quote example prompts, and I don't want the model to follow those.

## Why Qwen3.5 9B

I compared the local models on 16 questions with known answers. A judge model checked each answer
against a list of 56 required ideas in total:

| Model | Required ideas covered | Statements flagged wrong |
|---|---:|---:|
| Qwen3.5 0.8B | 57% | 14 |
| Qwen3.5 2B | 64% | 14 |
| Qwen3.5 4B | 75% | 7 |
| **Qwen3.5 9B** | **79%** | **7** |

The gap between 4B and 9B is small (two ideas), but 9B was at least as good on everything the judge
checked and it still fits on my GPU, so I took the bigger one. The Claude models did better (88% to 98%, with nothing flagged wrong),
which is why they are in the app as an option. The downside is that they send the question and the
passages to an API, while with the local model everything stays on my PC.

## The final output

This is a real answer from the app, taken from one of my saved chats (the math is shown the way the
app shows it):

<details open>
<summary>Output: "What is LSTM?"</summary>

> LSTM stands for Long Short-Term Memory, and it is a type of recurrent neural network architecture designed specifically to handle sequences where causality and order matter [2]. It was developed by Sepp Hochreiter and Jürgen Schmidhuber in 1997 as a solution to the vanishing gradients problem that affects simpler recurrent networks like SimpleRNN [4]. Unlike basic cells, an LSTM cell can retain information across many timesteps, effectively acting like a conveyor belt that transports data intact from earlier points in a sequence to later ones [4]. This architecture allows the model to detect long-term dependencies in the data and generally leads to faster convergence during training [1]. The internal mechanism involves computing new states for the carry track (often denoted as $c_t$) by combining input gates ($i_t$), forget gates ($f_t$), and candidate values ($k_t$) through specific activation functions and dot products [3][4].
>
> **Sources**
>
> 1. Géron, pp. 514–515, Handling Long Sequences
> 2. Chollet, p. 364, 13.3 Recurrent neural networks
> 3. Chollet, p. 371, 13.3 Recurrent neural networks
> 4. Chollet, pp. 369–370, 13.3 Recurrent neural networks
> 5. Chollet, p. 378, 13.3 Recurrent neural networks
>
> *qwen3.5:9b, 3.4 s*

</details>

Each sentence ends with a citation that points to one of the sources listed under it. Source 5 came
back from search but wasn't used in the answer.
