import sqlite3
import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
import logging
import os

# Limit torch threads and supress tf warnings if installed
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

DB_NAME = 'reddit_data.db'

def init_sentiment_columns():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("ALTER TABLE posts ADD COLUMN sentiment_score REAL")
        c.execute("ALTER TABLE posts ADD COLUMN sentiment_label TEXT")
        conn.commit()
    except sqlite3.OperationalError:
        pass # Columns probably exist
    conn.close()

def analyze_sentiments():
    init_sentiment_columns()
    
    # Try loading RoBERTa, fallback to VADER
    use_roberta = False
    try:
        from transformers import pipeline
        logging.info("Loading RoBERTa model. This may take a moment...")
        sentiment_pipeline = pipeline("sentiment-analysis", model="cardiffnlp/twitter-roberta-base-sentiment", top_k=None)
        use_roberta = True
        logging.info("RoBERTa model loaded successfully.")
    except Exception as e:
        logging.error(f"Failed to load RoBERTa: {e}. Falling back to VADER.")
        
    analyzer = SentimentIntensityAnalyzer()
    
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query("SELECT id, title, content FROM posts WHERE sentiment_score IS NULL", conn)
    
    if df.empty:
        logging.info("No new posts to analyze.")
        conn.close()
        return

    logging.info(f"Analyzing sentiment for {len(df)} posts/comments...")
    
    updates = []
    for index, row in df.iterrows():
        text = f"{row['title']} {row['content']}"
        
        if use_roberta:
            try:
                # RoBERTa limits to 512 tokens. Truncate text roughly to 1500 chars
                truncated_text = text[:1500]
                results = sentiment_pipeline(truncated_text)[0]
                
                # Format: [{'label': 'LABEL_2', 'score': 0.9}, ...]
                best_result = sorted(results, key=lambda x: x['score'], reverse=True)[0]
                
                # cardiffnlp/twitter-roberta-base-sentiment labels: 0->Negative, 1->Neutral, 2->Positive
                label_map = {'LABEL_0': 'Negative', 'LABEL_1': 'Neutral', 'LABEL_2': 'Positive'}
                label = label_map.get(best_result['label'], 'Neutral')
                
                # Convert score to a comparable compound value (-1 to 1)
                score = best_result['score']
                if label == 'Negative': compound = -score
                elif label == 'Neutral': compound = 0.0
                else: compound = score
                
            except Exception as e:
                logging.warning(f"RoBERTa failed for post {row['id']}: {e}. Using VADER.")
                vs = analyzer.polarity_scores(text)
                compound = vs['compound']
                if compound >= 0.05: label = 'Positive'
                elif compound <= -0.05: label = 'Negative'
                else: label = 'Neutral'
        else:
            vs = analyzer.polarity_scores(text)
            compound = vs['compound']
            if compound >= 0.05: label = 'Positive'
            elif compound <= -0.05: label = 'Negative'
            else: label = 'Neutral'
            
        updates.append((compound, label, row['id']))
        
    c = conn.cursor()
    c.executemany("UPDATE posts SET sentiment_score = ?, sentiment_label = ? WHERE id = ?", updates)
    conn.commit()
    conn.close()
    
    logging.info("Sentiment analysis complete.")

if __name__ == '__main__':
    analyze_sentiments()
