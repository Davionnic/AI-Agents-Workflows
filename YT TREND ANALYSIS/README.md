# YouTube Trend Analysis

Streamlit app that scrapes YouTube channel transcripts with [Bright Data](https://brightdata.com/) and runs a two-agent CrewAI pipeline to surface topics, trends, sentiment, and actionable insights.

Part of the [AI Agents & Workflows](../) monorepo.

## Features

- **Bright Data scraping**: pull videos and formatted transcripts from YouTube channel URLs
- **Two-agent crew**: analysis agent + response synthesizer
- **Flexible LLM**: OpenAI GPT-4o when a key is set, otherwise local Ollama (`llama3.2`)
- **Streamlit UI**: enter channels, run the pipeline, and review the report in-app

## Setup

```bash
cd "YT TREND ANALYSIS"
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env   # then fill in your keys
```

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `BRIGHT_DATA_API_KEY` | For new scrapes only | Bright Data API key for YouTube scraping |
| `OPENAI_API_KEY` | No* | OpenAI key for GPT-4o (default when set) |

\* Leave `OPENAI_API_KEY` empty to use Ollama locally (`ollama pull llama3.2`).

## Run

```bash
streamlit run app.py
```

## How it works

1. Enter YouTube channel URLs in the Streamlit UI.
2. Bright Data scrapes videos and formatted transcripts.
3. Transcripts are saved to `transcripts/`; only the current scrape is passed to the agent crew.
4. **Analysis agent** reads transcripts and produces a structured report (topics, trends, sentiment, keywords).
5. **Response synthesizer agent** turns that report into a concise summary with recommendations.

Agent roles and tasks are defined in `config.yaml`.

To rerun analysis without making another Bright Data request, open **Saved
transcripts**, choose the files you want, and click **Analyze Saved Transcripts**.
New scrapes never include older transcript files automatically, even when the files
remain on disk. The generated report lists its transcript sources. Both LLM
backends receive the selected transcript text inline, subject to the existing
context limit (20,000 characters locally; 100,000 via OpenAI), and do not read
unrelated files from the filesystem.

## Project structure

```
YT TREND ANALYSIS/
├── app.py                  # Streamlit UI and CrewAI orchestration
├── brightdata_scrapper.py  # Bright Data API client
├── config.yaml             # Agent and task definitions
├── requirements.txt
├── .env.example
├── assets/                 # UI branding images
└── transcripts/            # Generated transcript files (gitignored)
```

## License

MIT
