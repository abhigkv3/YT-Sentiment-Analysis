import streamlit as st
from googleapiclient.discovery import build
import pandas as pd
from groq import Groq
import plotly.express as px
from wordcloud import WordCloud
import matplotlib.pyplot as plt
from io import BytesIO
import os

# Page config
st.set_page_config(
    page_title="YouTube Comment Sentiment Analyzer",
    page_icon="🎭",
    layout="wide"
)

# ── Branding Header ────────────────────────
col_logo, col_title = st.columns([1, 6])
with col_logo:
    st.markdown(
        """
        <div style='background: linear-gradient(135deg, #667eea, #764ba2);
                    border-radius: 12px;
                    padding: 10px;
                    text-align: center;
                    margin-top: 8px;'>
            <span style='font-size: 28px;'>🎭</span><br>
            <span style='color: white; font-size: 10px; font-weight: bold;'>AS</span>
        </div>
        """,
        unsafe_allow_html=True
    )
with col_title:
    st.title("YouTube Comment Sentiment Analyzer")
    st.markdown(
        "<p style='color: gray; font-size: 13px; margin-top: -10px;'>"
        "Developed by <b>Abhishek Singh</b> | "
        "Business Analyst & GenAI Enthusiast</p>",
        unsafe_allow_html=True
    )

st.markdown("---")

# ── API Keys ───────────────────────────────
youtube_api_key = os.getenv("YOUTUBE_API_KEY")
groq_api_key = os.getenv("GROQ_API_KEY")

if not youtube_api_key:
    youtube_api_key = st.sidebar.text_input(
        "YouTube API Key",
        type="password",
        placeholder="AIzaSy..."
    )
if not groq_api_key:
    groq_api_key = st.sidebar.text_input(
        "Groq API Key",
        type="password",
        placeholder="gsk_..."
    )

st.sidebar.markdown("---")
st.sidebar.markdown(
    "<div style='text-align:center; color: gray; font-size: 12px;'>"
    "Built by <b>Abhishek Singh</b><br>"
    "Business Analyst & GenAI Enthusiast"
    "</div>",
    unsafe_allow_html=True
)

# ── Functions ──────────────────────────────

def get_comments(youtube, video_id):
    """
    FIX 1: max_comments limit hataya — ab saare comments fetch honge.
    FIX 2: replies bhi fetch honge (part='snippet,replies').
    """
    comments = []
    try:
        request = youtube.commentThreads().list(
            part="snippet,replies",       # FIX: replies bhi include
            videoId=video_id,
            maxResults=100,
            textFormat="plainText"
        )
        response = request.execute()

        for item in response["items"]:
            # Top-level comment
            comment = item["snippet"]["topLevelComment"]["snippet"]
            comments.append({
                "Comment": comment["textDisplay"],
                "Likes": comment["likeCount"],
                "Date": comment["publishedAt"][:10]
            })
            # FIX: Replies bhi add karo
            if "replies" in item:
                for reply in item["replies"]["comments"]:
                    r = reply["snippet"]
                    comments.append({
                        "Comment": r["textDisplay"],
                        "Likes": r["likeCount"],
                        "Date": r["publishedAt"][:10]
                    })

        next_page_token = response.get("nextPageToken")

        # FIX: Koi limit nahi — jab tak pages hain, fetch karte raho
        while next_page_token:
            request = youtube.commentThreads().list(
                part="snippet,replies",
                videoId=video_id,
                maxResults=100,
                pageToken=next_page_token,
                textFormat="plainText"
            )
            response = request.execute()

            for item in response["items"]:
                comment = item["snippet"]["topLevelComment"]["snippet"]
                comments.append({
                    "Comment": comment["textDisplay"],
                    "Likes": comment["likeCount"],
                    "Date": comment["publishedAt"][:10]
                })
                if "replies" in item:
                    for reply in item["replies"]["comments"]:
                        r = reply["snippet"]
                        comments.append({
                            "Comment": r["textDisplay"],
                            "Likes": r["likeCount"],
                            "Date": r["publishedAt"][:10]
                        })

            next_page_token = response.get("nextPageToken")

    except Exception as e:
        st.error(f"Error: {str(e)}")

    return comments  # FIX: Poora return, koi slice nahi


def analyze_sentiment_batch(comments_list, groq_api_key):
    client = Groq(api_key=groq_api_key)
    sentiments = []
    batch_size = 20       # FIX: 10 se 20 kiya — faster processing
    progress = st.progress(0)
    total = len(comments_list)

    for i in range(0, total, batch_size):
        batch = comments_list[i:i+batch_size]
        numbered = "\n".join([f"{j+1}. {c}" for j, c in enumerate(batch)])
        prompt = f"""Analyze the sentiment of each comment below.
Reply ONLY with a numbered list like:
1. Positive
2. Negative
3. Neutral

Comments:
{numbered}"""
        try:
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=400    # FIX: 200 se 400 kiya — larger batches ke liye
            )
            result = response.choices[0].message.content.strip()
            lines = result.split("\n")
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                if "positive" in line.lower():
                    sentiments.append("Positive")
                elif "negative" in line.lower():
                    sentiments.append("Negative")
                elif "neutral" in line.lower():
                    sentiments.append("Neutral")
        except Exception:
            for _ in batch:
                sentiments.append("Neutral")
        progress.progress(min((i + batch_size) / total, 1.0))

    progress.empty()
    return sentiments


def convert_to_excel(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sentiment Analysis')
    return output.getvalue()


def show_dashboard(df, video_id):
    """Dashboard show karo"""

    # Metrics
    total = len(df)
    positive = len(df[df["Sentiment"] == "Positive"])
    negative = len(df[df["Sentiment"] == "Negative"])
    neutral = len(df[df["Sentiment"] == "Neutral"])

    st.markdown("## 📊 Sentiment Dashboard")
    st.markdown("---")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("💬 Total Comments", total)
    col2.metric("😊 Positive", f"{positive} ({positive*100//total}%)")
    col3.metric("😤 Negative", f"{negative} ({negative*100//total}%)")
    col4.metric("😐 Neutral", f"{neutral} ({neutral*100//total}%)")

    st.markdown("---")

    # Pie + Bar
    col1, col2 = st.columns(2)
    pie_data = df["Sentiment"].value_counts().reset_index()
    pie_data.columns = ["Sentiment", "Count"]

    with col1:
        st.subheader("🥧 Sentiment Distribution")
        fig_pie = px.pie(
            pie_data,
            values="Count",
            names="Sentiment",
            color="Sentiment",
            color_discrete_map={
                "Positive": "#00C49F",
                "Negative": "#FF4B4B",
                "Neutral": "#FFBB28"
            }
        )
        st.plotly_chart(fig_pie, use_container_width=True)

    with col2:
        st.subheader("📈 Sentiment Count")
        fig_bar = px.bar(
            pie_data,
            x="Sentiment",
            y="Count",
            color="Sentiment",
            color_discrete_map={
                "Positive": "#00C49F",
                "Negative": "#FF4B4B",
                "Neutral": "#FFBB28"
            }
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    # Word Cloud
    st.markdown("---")
    st.subheader("☁️ Word Cloud — Most Common Words")
    col1, col2, col3 = st.columns(3)

    for sentiment, col in zip(
        ["Positive", "Negative", "Neutral"],
        [col1, col2, col3]
    ):
        filtered = df[df["Sentiment"] == sentiment]["Comment"]
        if len(filtered) > 0:
            text = " ".join(filtered.tolist())
            wordcloud = WordCloud(
                width=400,
                height=300,
                background_color="white",
                max_words=50
            ).generate(text)
            fig, ax = plt.subplots(figsize=(5, 3))
            ax.imshow(wordcloud, interpolation='bilinear')
            ax.axis("off")
            ax.set_title(f"{sentiment} Words", fontsize=12)
            with col:
                st.pyplot(fig)
            plt.close()

    # Top Comments
    st.markdown("---")
    st.subheader("🏆 Top 10 Most Liked Comments")
    top_comments = df.nlargest(10, "Likes")[
        ["Comment", "Sentiment", "Likes", "Date"]
    ]
    st.dataframe(top_comments, use_container_width=True)

    # All Comments + Filter
    st.markdown("---")
    st.subheader("📋 All Comments")
    filter_sentiment = st.selectbox(
        "Filter by Sentiment:",
        ["All", "Positive", "Negative", "Neutral"]
    )
    filtered_df = df if filter_sentiment == "All" else df[
        df["Sentiment"] == filter_sentiment
    ]
    st.dataframe(filtered_df, use_container_width=True)

    # Download
    st.markdown("---")
    st.subheader("📥 Download karo:")
    video_id_clean = video_id.replace("-", "_")
    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            label="⬇️ CSV Download",
            data=df.to_csv(index=False),
            file_name=f"{video_id_clean}_sentiment.csv",
            mime="text/csv"
        )
    with col2:
        st.download_button(
            label="⬇️ Excel Download",
            data=convert_to_excel(df),
            file_name=f"{video_id_clean}_sentiment.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    # Footer branding
    st.markdown("---")
    st.markdown(
        "<div style='text-align:center; color: gray; font-size: 13px; padding: 10px;'>"
        "🎭 YouTube Comment Sentiment Analyzer<br>"
        "Built with ❤️ by <b>Abhishek Singh</b> | "
        "Business Analyst & GenAI Enthusiast"
        "</div>",
        unsafe_allow_html=True
    )


# ── Main App ───────────────────────────────

video_id = st.text_input(
    "🎬 Video ID daalo",
    placeholder="dQw4w9WgXcQ"
)

# FIX: Slider hataya — ab saare comments fetch honge automatically
st.info("💡 Video ID YouTube URL mein hota hai: youtube.com/watch?v=**VIDEO_ID** | Saare comments automatically fetch honge!")

# Session state — data store karne ke liye
if "sentiment_df" not in st.session_state:
    st.session_state.sentiment_df = None
if "analyzed_video_id" not in st.session_state:
    st.session_state.analyzed_video_id = None

# Analyze button
if st.button("🚀 Analyze Karo!", type="primary"):
    if not youtube_api_key or not groq_api_key:
        st.error("Dono API Keys daalo!")
    elif not video_id:
        st.error("Video ID daalo!")
    else:
        with st.spinner("💬 Comments fetch ho rahe hain... (saare comments aa rahe hain, thoda time lagega)"):
            youtube = build("youtube", "v3", developerKey=youtube_api_key)
            comments_data = get_comments(youtube, video_id)  # FIX: max_comments parameter hataya

        if not comments_data:
            st.error("Comments nahi mile! Video ID check karo.")
        else:
            st.success(f"✅ {len(comments_data)} comments fetch ho gaye!")
            st.info("🤖 AI sentiment analyze kar raha hai...")

            comments_list = [c["Comment"] for c in comments_data]
            sentiments = analyze_sentiment_batch(comments_list, groq_api_key)

            df = pd.DataFrame(comments_data)
            while len(sentiments) < len(df):
                sentiments.append("Neutral")
            df["Sentiment"] = sentiments[:len(df)]
            df["Likes"] = pd.to_numeric(df["Likes"])

            # Session state mein save karo
            st.session_state.sentiment_df = df
            st.session_state.analyzed_video_id = video_id

            st.success("✅ Analysis complete! Ab 'Dashboard Dekho' button click karo!")

# ── Dashboard Button ───────────────────────
if st.session_state.sentiment_df is not None:
    st.markdown("---")
    if st.button("📊 Dashboard Dekho!", type="primary"):
        show_dashboard(
            st.session_state.sentiment_df,
            st.session_state.analyzed_video_id
        )