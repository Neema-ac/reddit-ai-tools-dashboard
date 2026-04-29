import sqlite3
import datetime
import time
import logging
import requests
import random

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

DB_NAME = 'reddit_data.db'
SUBREDDITS = ['artificial', 'ChatGPT', 'ClaudeAI', 'singularity']
AI_TOOLS = ['ChatGPT', 'Claude', 'Gemini', 'Copilot', 'Perplexity']

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id TEXT PRIMARY KEY,
            subreddit TEXT,
            title TEXT,
            content TEXT,
            author TEXT,
            created_utc INTEGER,
            score INTEGER,
            url TEXT,
            is_comment BOOLEAN,
            parent_id TEXT,
            tool_keyword TEXT
        )
    ''')
    conn.commit()
    conn.close()

def insert_post(conn, post_data):
    c = conn.cursor()
    c.execute('''
        INSERT OR IGNORE INTO posts (id, subreddit, title, content, author, created_utc, score, url, is_comment, parent_id, tool_keyword)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        post_data['id'], post_data['subreddit'], post_data['title'], post_data['content'], 
        post_data.get('author', '[deleted]'), post_data['created_utc'], post_data['score'], 
        post_data['url'], post_data['is_comment'], post_data.get('parent_id', None),
        post_data['tool_keyword']
    ))
    conn.commit()

def scrape_reddit():
    init_db()
    conn = sqlite3.connect(DB_NAME)
    
    headers = {'User-Agent': 'windows:ai_tools_sentiment:v1.0 (by /u/reddit_analyzer)'}
    
    for sub_name in SUBREDDITS:
        logging.info(f"Scraping r/{sub_name}...")
        for tool in AI_TOOLS:
            logging.info(f"Searching for {tool} in r/{sub_name}...")
            url = f"https://www.reddit.com/r/{sub_name}/search.json?q={tool}&restrict_sr=1&sort=new&limit=25"
            
            try:
                response = requests.get(url, headers=headers)
                if response.status_code == 429:
                    logging.warning("Rate limited by Reddit API. Waiting 10 seconds...")
                    time.sleep(10)
                    response = requests.get(url, headers=headers)
                    
                if response.status_code == 200:
                    data = response.json()
                    children = data.get('data', {}).get('children', [])
                    for child in children:
                        post = child['data']
                        post_data = {
                            'id': post.get('id', str(random.randint(1000, 99999))),
                            'subreddit': sub_name,
                            'title': post.get('title', ''),
                            'content': post.get('selftext', ''),
                            'author': post.get('author', '[deleted]'),
                            'created_utc': int(post.get('created_utc', time.time())),
                            'score': post.get('score', 0),
                            'url': f"https://reddit.com{post.get('permalink', '')}",
                            'is_comment': False,
                            'parent_id': None,
                            'tool_keyword': tool
                        }
                        insert_post(conn, post_data)
                        
                        # Fetch top comments for this post
                        post_id = post.get('id')
                        if post_id:
                            comment_url = f"https://www.reddit.com/r/{sub_name}/comments/{post_id}.json?limit=5"
                            try:
                                time.sleep(1) # respectful delay
                                c_resp = requests.get(comment_url, headers=headers)
                                if c_resp.status_code == 200:
                                    c_data = c_resp.json()
                                    if len(c_data) > 1:
                                        comments = c_data[1].get('data', {}).get('children', [])
                                        for c in comments:
                                            if c.get('kind') == 't1': # t1 represents a comment
                                                c_node = c['data']
                                                c_data_insert = {
                                                    'id': c_node.get('id', str(random.randint(1000, 99999))),
                                                    'subreddit': sub_name,
                                                    'title': f"Comment on: {post.get('title', '')[:40]}...",
                                                    'content': c_node.get('body', ''),
                                                    'author': c_node.get('author', '[deleted]'),
                                                    'created_utc': int(c_node.get('created_utc', time.time())),
                                                    'score': c_node.get('score', 0),
                                                    'url': f"https://reddit.com{c_node.get('permalink', '')}",
                                                    'is_comment': True,
                                                    'parent_id': post_id,
                                                    'tool_keyword': tool
                                                }
                                                insert_post(conn, c_data_insert)
                            except Exception as ce:
                                logging.error(f"Error fetching comments for {post_id}: {ce}")
                else:
                    logging.warning(f"Failed to fetch {url}: {response.status_code}")
                    
                time.sleep(2) # Respectful delay between requests to avoid rate limits
            except Exception as e:
                logging.error(f"Error scraping {tool} in {sub_name}: {e}")
                
    conn.close()
    logging.info("Scraping complete.")

if __name__ == '__main__':
    scrape_reddit()
