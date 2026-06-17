# Genomics Annotation Cloud Service

A Flask-based genomic annotation platform originally designed for AWS, now refactored with a local-first runtime so the full job workflow can be demonstrated without active cloud resources.

## What It Demonstrates

- Flask web application for submitting VCF annotation jobs.
- Asynchronous job processing through a worker model.
- Cloud architecture experience with S3, SNS/SQS, DynamoDB, RDS, Secrets Manager, and Glacier-style archival.
- Local backend that mirrors the AWS flow with SQLite, local file storage, and a polling worker.
- Result retention workflow for free users and restore behavior for premium users.

## Architecture

```text
User
  -> Flask Web App
      -> Job metadata store
      -> Input/result storage
      -> Job queue
  -> Annotation Worker
      -> AnnTools runner or local demo fallback
      -> Result/log storage
      -> Archive/restore workflow
```

Original AWS mapping:

```text
Flask upload flow        -> S3 presigned upload
Job metadata             -> DynamoDB and RDS profile data
Job dispatch             -> SNS/SQS
Worker execution         -> EC2-hosted annotator
Result storage           -> S3
Archival and restoration -> Glacier, SQS, SNS
Secrets                  -> AWS Secrets Manager
```

Local runnable mapping:

```text
Flask upload flow        -> Flask multipart upload
Job metadata             -> SQLite
Job dispatch             -> SQLite-backed pending jobs
Worker execution         -> local_worker.py
Result storage           -> data/results
Archival and restoration -> data/archive
Authentication           -> local development session
```

## Run Locally

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Start the web app:

```bash
cd web
python dev_run_gas.py
```

In another terminal, run the worker:

```bash
source .venv/bin/activate
python local_worker.py
```

Open `http://127.0.0.1:5000`, choose Login, upload a VCF file, then let the worker process the pending job.

For a one-shot worker run:

```bash
python local_worker.py --once
```

## Stop the Local App

If the web server or worker is running in the current terminal, press:

```bash
Ctrl+C
```

If the web app is still running on port `5000`, stop only the `Python` process shown by `lsof`:

```bash
lsof -i :5000
kill <PID>
```

## Configuration

Copy `.env.example` if you want to customize local settings:

```bash
cp .env.example .env
```

The default runtime uses:

```text
AUTH_BACKEND=dev
STORAGE_BACKEND=local
QUEUE_BACKEND=local
DATA_DIR=./data
```

Optional AWS dependencies are separated into `requirements-aws.txt`. The old AWS-oriented scripts and `.ini` files are retained as reference adapters, but account-specific identifiers have been replaced with placeholders.

## Project Layout

- `web/` - Flask web application, templates, local services, and SQLAlchemy models.
- `ann/` - Original annotation worker scripts and AnnTools integration points.
- `util/` - Original archive, restore, and thaw worker utilities.
- `aws/` - Historical AWS setup notes.
- `local_worker.py` - Local worker for processing pending annotation jobs.
- `requirements.txt` - Local demo dependencies.
- `requirements-aws.txt` - Optional AWS/cloud integration dependencies.
