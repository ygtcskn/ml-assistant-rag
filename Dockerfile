# The recipe Hugging Face follows to build and start the public site.

# 1. A clean Linux with Python 3.12, and uv (the same tool as on the PC)
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# 2. Hugging Face runs the app as user 1000, so give it a home it can write in (data/, the model download)
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/app/.venv/bin:$PATH \
    HF_HOME=/home/user/.cache/huggingface \
    UV_PYTHON_DOWNLOADS=never \
    PUBLIC_MODE=1
WORKDIR /home/user/app

# 3. The packages first: Docker keeps this step and only redoes it when pyproject.toml or uv.lock change
COPY --chown=user pyproject.toml uv.lock README.md .python-version ./
COPY --chown=user examples ./examples
RUN uv sync --frozen --no-install-project

# 4. Then the code, the book and paper lists, and the "How it's built" pages
COPY --chown=user src ./src
COPY --chown=user config ./config
COPY --chown=user docs ./docs
COPY --chown=user start.sh ./
RUN uv sync --frozen

# 5. Hugging Face shows whatever answers on port 7860
EXPOSE 7860
CMD ["bash", "start.sh"]
