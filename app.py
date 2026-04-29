import sqlite3
import pandas as pd
import dash
from dash import dcc, html, Input, Output, dash_table
import dash_bootstrap_components as dbc
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import datetime as dt
import base64
from io import BytesIO
from wordcloud import WordCloud
import subprocess

# Initialize app with modern theme
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.CYBORG], suppress_callback_exceptions=True)
app.title = "Reddit AI Tools Sentiment Dashboard"

DB_NAME = 'reddit_data.db'

def load_data():
    try:
        conn = sqlite3.connect(DB_NAME)
        # Verify the sentiment columns exist before reading to avoid OperationalError if run before sentiment.py
        c = conn.cursor()
        c.execute("PRAGMA table_info(posts)")
        columns = [info[1] for info in c.fetchall()]
        
        if 'sentiment_score' not in columns:
            conn.close()
            return pd.DataFrame()

        df = pd.read_sql_query("SELECT * FROM posts WHERE sentiment_score IS NOT NULL", conn)
        conn.close()
        if not df.empty:
            df['created_datetime'] = pd.to_datetime(df['created_utc'], unit='s')
            df['date'] = df['created_datetime'].dt.date
            df['hour'] = df['created_datetime'].dt.hour
            df['day_of_week'] = df['created_datetime'].dt.day_name()
        return df
    except Exception as e:
        print(f"Error loading data: {e}")
        return pd.DataFrame()

# Initial Data Load
df_initial = load_data()

# Layout
app.layout = dbc.Container([
    dbc.Row([
        dbc.Col(html.H1("🤖 AI Tools Reddit Sentiment Dashboard", className="text-center text-primary mb-4 mt-4"), width=12)
    ]),
    
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    html.H4("Filters", className="card-title"),
                    
                    dbc.Button(
                        [dbc.Spinner(size="sm", spinner_class_name="me-2"), "Refresh Data"],
                        id="refresh-btn",
                        color="primary",
                        size="sm",
                        className="mb-3 w-100"
                    ),
                    
                    html.Label("Select Subreddits:"),
                    dcc.Dropdown(
                        id='subreddit-filter',
                        options=[{'label': f"r/{sub}", 'value': sub} for sub in (df_initial['subreddit'].unique() if not df_initial.empty else [])],
                        value=list(df_initial['subreddit'].unique()) if not df_initial.empty else [],
                        multi=True,
                        className="mb-3"
                    ),
                    
                    html.Label("Select AI Tools:"),
                    dcc.Dropdown(
                        id='tool-filter',
                        options=[{'label': tool, 'value': tool} for tool in (df_initial['tool_keyword'].unique() if not df_initial.empty else [])],
                        value=list(df_initial['tool_keyword'].unique()) if not df_initial.empty else [],
                        multi=True,
                        className="mb-3"
                    ),
                    
                    html.Label("Date Range:"),
                    dcc.DatePickerRange(
                        id='date-filter',
                        min_date_allowed=df_initial['date'].min() if not df_initial.empty else dt.date(2023, 1, 1),
                        max_date_allowed=df_initial['date'].max() if not df_initial.empty else dt.date.today(),
                        start_date=df_initial['date'].min() if not df_initial.empty else dt.date(2023, 1, 1),
                        end_date=df_initial['date'].max() if not df_initial.empty else dt.date.today(),
                        className="mb-3"
                    ),
                    
                    html.Div(id='data-status', className="mt-3 text-muted")
                ])
            ], className="mb-4 shadow")
        ], md=3),
        
        dbc.Col([
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            dcc.Graph(id='sentiment-over-time')
                        ])
                    ], className="mb-4 shadow")
                ], md=12)
            ]),
            
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            dcc.Graph(id='sentiment-comparison')
                        ])
                    ], className="mb-4 shadow")
                ], md=6),
                
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            dcc.Graph(id='volume-heatmap')
                        ])
                    ], className="mb-4 shadow")
                ], md=6)
            ]),
            
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            html.H5("Word Cloud of Posts", className="card-title text-center"),
                            html.Img(id='wordcloud-img', style={'width': '100%', 'maxHeight': '400px', 'objectFit': 'contain', 'display': 'block', 'margin': 'auto'})
                        ])
                    ], className="mb-4 shadow")
                ], md=12)
            ])
        ], md=9)
    ]),
    
    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader(html.H4("Top 10 Most Positive Posts/Comments")),
                dbc.CardBody([
                    html.Div(id='positive-table')
                ])
            ], className="mb-4 shadow border-success")
        ], md=6),
        
        dbc.Col([
            dbc.Card([
                dbc.CardHeader(html.H4("Top 10 Most Negative Posts/Comments")),
                dbc.CardBody([
                    html.Div(id='negative-table')
                ])
            ], className="mb-4 shadow border-danger")
        ], md=6)
    ])
    
], fluid=True, className="p-4")


@app.callback(
    [Output('sentiment-over-time', 'figure'),
     Output('sentiment-comparison', 'figure'),
     Output('volume-heatmap', 'figure'),
     Output('wordcloud-img', 'src'),
     Output('positive-table', 'children'),
     Output('negative-table', 'children'),
     Output('data-status', 'children'),
     Output('subreddit-filter', 'options'),
     Output('tool-filter', 'options')],
    [Input('refresh-btn', 'n_clicks'),
     Input('subreddit-filter', 'value'),
     Input('tool-filter', 'value'),
     Input('date-filter', 'start_date'),
     Input('date-filter', 'end_date')]
)
def update_dashboard(n_clicks, subreddits, tools, start_date, end_date):
    ctx = dash.callback_context
    if ctx.triggered and ctx.triggered[0]['prop_id'] == 'refresh-btn.n_clicks':
        # Run scraping and sentiment analysis
        subprocess.run(["python", "scraper.py"])
        subprocess.run(["python", "sentiment.py"])
        
    df = load_data()
    
    if df.empty:
        return go.Figure(), go.Figure(), go.Figure(), "", "No data available.", "No data available.", "Database is empty. Run scraper.py and sentiment.py.", [], []
        
    sub_opts = [{'label': f"r/{sub}", 'value': sub} for sub in df['subreddit'].unique()]
    tool_opts = [{'label': tool, 'value': tool} for tool in df['tool_keyword'].unique()]
    
    if not subreddits:
        subreddits = list(df['subreddit'].unique())
    if not tools:
        tools = list(df['tool_keyword'].unique())

    # Filter data
    mask = (
        (df['subreddit'].isin(subreddits)) &
        (df['tool_keyword'].isin(tools)) &
        (df['date'] >= pd.to_datetime(start_date).date()) &
        (df['date'] <= pd.to_datetime(end_date).date())
    )
    dff = df[mask]
    
    if dff.empty:
        return go.Figure(), go.Figure(), go.Figure(), "", "No data matching filters.", "No data matching filters.", f"Loaded 0 records based on filters.", sub_opts, tool_opts
    
    # 1. Sentiment over time
    daily_sentiment = dff.groupby(['date', 'sentiment_label']).size().unstack(fill_value=0).reset_index()
    # Normalize to percentages
    total = daily_sentiment[['Negative', 'Neutral', 'Positive']].sum(axis=1) if all(x in daily_sentiment.columns for x in ['Negative', 'Neutral', 'Positive']) else 1
    
    fig_time = go.Figure()
    colors = {'Positive': '#00E676', 'Neutral': '#9E9E9E', 'Negative': '#FF1744'}
    
    for label in ['Positive', 'Neutral', 'Negative']:
        if label in daily_sentiment.columns:
            fig_time.add_trace(go.Scatter(
                x=daily_sentiment['date'], 
                y=daily_sentiment[label] / total * 100,
                mode='lines+markers',
                name=label,
                line=dict(color=colors[label], width=3)
            ))
            
    fig_time.update_layout(
        title="Sentiment Trends Over Time (%)",
        xaxis_title="Date",
        yaxis_title="Percentage of Posts",
        template="plotly_dark",
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)'
    )
    
    # 2. Per-tool sentiment comparison
    tool_sentiment = dff.groupby(['tool_keyword', 'sentiment_label']).size().unstack(fill_value=0).reset_index()
    fig_comp = px.bar(
        tool_sentiment, 
        x='tool_keyword', 
        y=[c for c in ['Positive', 'Neutral', 'Negative'] if c in tool_sentiment.columns],
        title="Sentiment Comparison by AI Tool",
        barmode='group',
        color_discrete_map=colors,
        template="plotly_dark"
    )
    fig_comp.update_layout(plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', xaxis_title="AI Tool", yaxis_title="Count")
    
    # 3. Post volume heatmap
    heatmap_data = dff.groupby(['day_of_week', 'hour']).size().reset_index(name='count')
    days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    heatmap_pivot = heatmap_data.pivot(index='day_of_week', columns='hour', values='count').reindex(days_order).fillna(0)
    
    fig_heat = px.imshow(
        heatmap_pivot,
        labels=dict(x="Hour of Day", y="Day of Week", color="Volume"),
        x=heatmap_pivot.columns if not heatmap_pivot.empty else [],
        y=heatmap_pivot.index if not heatmap_pivot.empty else [],
        color_continuous_scale="Viridis",
        title="Post Volume Heatmap",
        template="plotly_dark",
        aspect="auto"
    )
    fig_heat.update_layout(plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)')
    
    # Word Cloud
    wordcloud_src = ""
    if not dff.empty:
        text_data = " ".join(dff['title'].astype(str) + " " + dff['content'].astype(str))
        if text_data.strip():
            wc = WordCloud(width=800, height=400, background_color='rgba(255, 255, 255, 0)', mode="RGBA", colormap='cool').generate(text_data)
            img = BytesIO()
            wc.to_image().save(img, format='PNG')
            wordcloud_src = 'data:image/png;base64,' + base64.b64encode(img.getvalue()).decode()
    
    # Tables
    def generate_table(dataframe):
        # Format the URL as a markdown link for Dash table, or just return basic table
        table_df = dataframe[['subreddit', 'tool_keyword', 'title', 'sentiment_score', 'url']].copy()
        # Convert title to a string that won't break markdown if it has brackets
        table_df['title'] = table_df['title'].str.slice(0, 50) + "..."
        table_df['Link'] = "[View](" + table_df['url'] + ")"
        table_df = table_df.drop(columns=['url'])
        
        return dash_table.DataTable(
            data=table_df.to_dict('records'),
            columns=[
                {"name": i, "id": i} if i != 'Link' else {"name": i, "id": i, "presentation": "markdown"} 
                for i in table_df.columns
            ],
            style_table={'overflowX': 'auto'},
            style_cell={
                'backgroundColor': '#222',
                'color': 'white',
                'textAlign': 'left',
                'padding': '10px'
            },
            style_header={
                'backgroundColor': '#333',
                'fontWeight': 'bold'
            },
            markdown_options={"html": True}
        )
    
    top_pos = dff.nlargest(10, 'sentiment_score')
    pos_table = generate_table(top_pos) if not top_pos.empty else "No positive posts."
    
    top_neg = dff.nsmallest(10, 'sentiment_score')
    neg_table = generate_table(top_neg) if not top_neg.empty else "No negative posts."
    
    status_text = f"Analyzing {len(dff)} records."
    
    return fig_time, fig_comp, fig_heat, wordcloud_src, pos_table, neg_table, status_text, sub_opts, tool_opts

if __name__ == '__main__':
    app.run(debug=True, port=8050)
