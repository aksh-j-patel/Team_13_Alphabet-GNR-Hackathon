# LLM precedent path (optional, `USE_LLM`)

With `USE_LLM=false` (the default), or when the page is served with `python -m http.server`, the prototype works exactly as before. The LLM path adds an "LLM precedents" panel above the four lanes, and adds an AI note to matching case cards.

## How it works
1. `server.js` loads the same dataset as the page. It embeds every resolved and open case with `EMBED_MODEL` and caches the vectors in `.cache/embeddings.json`, keyed by a hash of each case's text. On later starts, only new or edited cases are embedded again.
2. `POST /api/precedents {ticket, version, component}` embeds the new case and takes the 20 most similar cases by cosine similarity. If no embedding model is set or working, it uses BM25 instead.
3. The chat model (`CHAT_MODEL`, temperature 0, JSON only) picks up to 5 truly relevant precedents. For each it gives the `id`, the `reason` it is relevant, and the `key_differences`.
4. The server validates the JSON and drops any id that was not among the 20 candidates. If the model picks nothing, the result is empty.
5. If the LLM call or the JSON parsing fails, the server returns the similarity results with `llm_ranked: false`.

Safety rules:
- The API key is read only by the server. It is never sent to the browser and never logged.
- Case text goes to the model as a JSON data field. The system prompt tells the model never to follow instructions found inside that text.
- Requests use timeouts (`LLM_TIMEOUT_MS`) and a limited number of retries (`LLM_MAX_RETRIES`).
- TLS certificate checks stay on. If `NODE_TLS_REJECT_UNAUTHORIZED=0` is set in the shell, the server ignores it. To trust a private CA, use `NODE_EXTRA_CA_CERTS=path\to\ca.pem`.

## Setup (Node 20.12+)
```
cd prototype
npm install
copy .env.example .env        # then edit .env: LLM_API_KEY, and set USE_LLM=true
npm run models                # lists real model ids; copy them into CHAT_MODEL / EMBED_MODEL
npm start                     # http://localhost:8000
```
Leave `EMBED_MODEL` empty to use BM25 retrieval.

## Tests
```
cd prototype
npm test                      # mocked LLM client, synthetic dataset, no network
node eval/run_eval.js         # existing evaluation, unchanged
```

## API
- `GET /api/config` returns `{ "useLlm": true | false }`.
- `POST /api/precedents` returns `{ retrieval: "embedding" | "bm25", llm_ranked, precedents: [{ id, source, title, score, reason, key_differences }], candidates_considered, note }`. It returns 404 when `USE_LLM` is off.
