import re

import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

MODEL = "openai/gpt-oss-120b"
MAX_CHARS = 12000  # keeps requests within Groq's free limits

# --- Cell 1: Page setup ---
st.set_page_config(page_title="YouTube Summarizer", page_icon="🎬")
st.title("🎬 YouTube Summarizer")

# --- Cell 2: API key box ---
api_key = st.sidebar.text_input("Paste your Groq API key", type="password")


# --- Cell 3: Get the transcript ---
def get_video_id(url):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([\w-]{11})", url)
    return match.group(1) if match else None


def get_transcript(video_id):
    # Use the first transcript the video has, in any language
    transcript = next(iter(YouTubeTranscriptApi().list(video_id)))
    return " ".join(part.text for part in transcript.fetch())


# --- Cell 4: Talk to Groq ---
def ask_groq(messages):
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(model=MODEL, messages=messages)
    return response.choices[0].message.content


# --- Cell 5: Summarize ---
url = st.text_input("YouTube link")
pasted = st.text_area("...or paste a transcript here")

if st.button("Summarize"):
    # Clear the previous video
    for key in ("transcript", "summary", "chat"):
        st.session_state.pop(key, None)

    if not api_key:
        st.error("Please paste your Groq API key in the sidebar.")
        st.stop()

    text = pasted.strip()
    if not text:
        video_id = get_video_id(url)
        if not video_id:
            st.error("Please enter a valid YouTube link or paste a transcript.")
            st.stop()
        try:
            with st.spinner("Getting transcript..."):
                text = get_transcript(video_id)
        except Exception:
            st.error("Couldn't get the transcript. Please paste it in the box instead.")
            st.stop()

    if len(text) > MAX_CHARS:
        st.warning("Long video: only the first part of the transcript is used.")
        text = text[:MAX_CHARS]

    prompt = (
        "Summarize this video transcript in English with three headings: "
        "Overview, Key Points (bullets), Conclusion.\n\n" + text
    )
    try:
        with st.spinner("Summarizing..."):
            summary = ask_groq([{"role": "user", "content": prompt}])
    except Exception as error:
        st.error(f"Groq error: {error}")
        st.stop()

    st.session_state.transcript = text
    st.session_state.summary = summary
    st.session_state.chat = []

# --- Cell 6: Follow-up questions ---
if "summary" in st.session_state:
    st.markdown(st.session_state.summary)
    st.divider()

    for message in st.session_state.chat:
        st.chat_message(message["role"]).markdown(message["content"])

    question = st.chat_input("Ask a question about the video")
    if question:
        st.chat_message("user").markdown(question)
        system = {
            "role": "system",
            "content": "Answer using only this video transcript. If the answer "
            "is not in it, say so.\n\n" + st.session_state.transcript,
        }
        user = {"role": "user", "content": question}
        try:
            with st.spinner("Thinking..."):
                # Send only the last 4 messages to stay within limits
                answer = ask_groq([system, *st.session_state.chat[-4:], user])
        except Exception as error:
            st.error(f"Groq error: {error}")
        else:
            st.chat_message("assistant").markdown(answer)
            st.session_state.chat += [user, {"role": "assistant", "content": answer}]
