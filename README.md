# Reddit AI Tools Sentiment Analysis Dashboard

A Python web application that scrapes Reddit posts about AI tools (ChatGPT, Claude, Gemini, Copilot, Perplexity) using Reddit's public JSON endpoints, analyzes their sentiment using VADER, and displays interactive visualizations in a Dash app.

## Setup Instructions

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Fetch Data:**
   Run the scraper to fetch recent data and store it in the local SQLite database.
   ```bash
   python scraper.py
   ```
   *Note: This uses Reddit's public JSON API endpoints and does not require credentials.*

3. **Analyze Sentiment:**
   Run the sentiment analysis script to compute scores using VADER.
   ```bash
   python sentiment.py
   ```

4. **Run the Dashboard:**
   Start the Dash application:
   ```bash
   python app.py
   ```
   Open [http://localhost:8050](http://localhost:8050) in your browser.
