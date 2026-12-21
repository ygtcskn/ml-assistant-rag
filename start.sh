#!/usr/bin/env bash
# Starts the public site, doing what the two terminals do on the PC.
set -e                                                     # stop at the first error, so the Space shows it

# 1. The chunks, vectors and covers from the private dataset (needs DATA_REPO and HF_TOKEN)
python -m ml_assistant_rag.fetch_data

# 2. The API in the background (&). Only the page talks to it, so it listens inside the container only.
uvicorn ml_assistant_rag.api.api:app --host 127.0.0.1 --port 8000 &
API_PID=$!

# 3. Wait until the API answers: the first start downloads the embedding model (about 8 GB)
echo "waiting for the API..."
until python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/models')" 2>/dev/null; do
    if ! kill -0 "$API_PID" 2>/dev/null; then              # the API stopped: show the error instead of waiting forever
        echo "the API failed to start"
        exit 1
    fi
    sleep 5
done
echo "the API is ready"

# 4. The page visitors see, on the port Hugging Face shows
exec streamlit run src/ml_assistant_rag/ui/app.py --server.port 7860 --server.address 0.0.0.0 --server.headless true
