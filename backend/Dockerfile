FROM python:3.12-slim

ARG INSTALL_DEV=true

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Create non-root runtime user
RUN groupadd --gid 10001 appgroup \
    && useradd --uid 10001 --gid appgroup --shell /usr/sbin/nologin --create-home appuser

COPY pyproject.toml ./

# Install dependencies cleanly before copying application code for better caching
RUN python -c "import pathlib, tomllib; p=tomllib.loads(pathlib.Path('pyproject.toml').read_text()); deps=p['project']['dependencies']; dev=p['project'].get('optional-dependencies',{}).get('dev',[]) if '${INSTALL_DEV}'.lower()=='true' else []; pathlib.Path('/tmp/reqs.txt').write_text('\n'.join(deps+dev)+'\n')" \
    && pip install -r /tmp/reqs.txt \
    && rm /tmp/reqs.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY tests ./tests

RUN chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
